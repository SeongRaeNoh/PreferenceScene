from __future__ import annotations

import copy
import hashlib
import os
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from .. import bench
from ..jev import JevError
from ..methods.base import Method, validate_plan
from . import registry
from .common import canonical, now_iso, plan_hash, scene_hash
from ..t2s import failrule
from .render import RenderError
from .users import ReplayMissing, UserContext

FORMAT = "ps2-episode/1"


class UserCallError(RuntimeError):
    pass


@dataclass(frozen=True)
class EpisodeJob:
    instance: dict
    method: registry.MethodSpec
    seed: int
    user_variant: str
    render_preset: str
    K: int = 3
    realize_seed: int = 0
    bench_version: str = "v2"

    @property
    def instance_id(self) -> str:
        return str(self.instance["instance_id"])

    @property
    def key(self) -> str:
        return f"{self.method.label}/{self.instance_id}__s{self.seed}__{self.user_variant}"

    def fingerprint(self) -> dict[str, Any]:
        fp = {"method": self.method.config(), "instance_id": self.instance_id, "seed": self.seed,
              "user_variant": self.user_variant, "render_preset": self.render_preset, "K": self.K,
              "realize_seed": self.realize_seed}
        if self.bench_version != "v2":
            fp["bench_version"] = self.bench_version
        if os.environ.get("PS2_RENDER_SELECT") == "1":
            fp["render_select"] = "cs1/1"
        return fp

    def fingerprint_hash(self) -> str:
        return hashlib.sha256(canonical(self.fingerprint())).hexdigest()[:16]


@dataclass
class EpisodeEnv:
    user: Any
    renderer: Any
    realize_fn: Callable[[str, dict, int], dict]
    user_sem: threading.Semaphore
    user_attempts: int = 3
    user_retry_sleep_s: float = 2.0
    versions: dict[str, Any] = field(default_factory=dict)
    preset_info: dict[str, Any] = field(default_factory=dict)
    load_schema: Callable[[str], dict] = bench.load_schema
    build_method: Callable[[registry.MethodSpec, int], Method] = registry.build
    realize_lock: threading.Lock = field(default_factory=threading.Lock)
    bench_version: str = "v2"


def default_realize(room: str, plan: dict, seed: int, **kw) -> dict:
    from ..realize.realize import realize
    return realize(room, plan, seed=seed, **kw)


def make_realize(version: str) -> Callable[[str, dict, int], dict]:
    if version == "v2":
        return default_realize
    if version in bench.V5_FAMILY:
        def realize_v5(room: str, plan: dict, seed: int, **kw) -> dict:
            from ..realize.counts import realize_v5 as rz5
            return rz5(room, plan, seed=seed, schema_version="v3", **kw)
        realize_v5.__name__ = f"realize_{version}"
        return realize_v5
    sv = bench.BASE_VERSION.get(version, version)

    def realize_v(room: str, plan: dict, seed: int, **kw) -> dict:
        from ..realize.realize import realize
        return realize(room, plan, seed=seed, schema_version=sv, **kw)
    realize_v.__name__ = f"realize_{version}"
    return realize_v


def check_instance_schema(inst: dict, schema: dict, version: str) -> None:
    sv = schema.get("version")
    if sv is not None and sv != version:
        raise ValueError(f"schema of {inst.get('room_type')} is version {sv!r}, the episode is benchmark {version!r}")
    hidden = inst.get("hidden_profile") or {}
    if version in bench.V5_FAMILY:
        check_v5_hidden(inst, schema, version)
    elif hidden and set(hidden) != set(schema.get("attributes") or {}):
        raise ValueError(f"instance {inst.get('instance_id')}: hidden-profile attributes do not match the "
                         f"benchmark-{version} schema of {inst.get('room_type')} (wrong benchmark version?)")
    if version in ("v3",) + bench.V4_FAMILY + bench.V5_FAMILY and "profile_kind" not in inst:
        raise ValueError(f"instance {inst.get('instance_id')} has no profile_kind: not a benchmark-{version} instance")


def check_v5_hidden(inst: dict, schema: dict, version: str) -> None:
    iid = inst.get("instance_id")
    hidden = inst.get("hidden_profile") or {}
    attrs = schema.get("attributes") or {}
    types = bench.slot_types(schema)
    if inst.get("bench_level") not in (None, schema.get("level")):
        raise ValueError(f"instance {iid} is level {inst.get('bench_level')!r}, the benchmark-{version} schema is "
                         f"level {schema.get('level')!r}")
    extra = sorted(set(hidden) - set(attrs))
    missing = sorted(a for a, t in types.items() if t == "l1" and a not in hidden)
    if extra or missing:
        raise ValueError(f"instance {iid}: hidden profile has attributes outside the benchmark-{version} schema of "
                         f"{inst.get('room_type')} {extra[:5]} or lacks L1 attributes {missing[:5]} (wrong benchmark version?)")
    bad = sorted(a for a, v in hidden.items() if v not in attrs[a] or v == bench.V5_UNSPEC)
    if bad:
        raise ValueError(f"instance {iid}: hidden values not in the schema or 'unspecified': {bad[:5]}")


def _ask_user(env: EpisodeEnv, ctx: UserContext) -> dict[str, Any]:
    errors: list[str] = []
    for a in range(1, env.user_attempts + 1):
        t0 = time.monotonic()
        with env.user_sem:
            t1 = time.monotonic()
            try:
                rec = dict(env.user.respond(ctx))
                if not isinstance(rec.get("critique"), str) or not rec["critique"].strip():
                    raise UserCallError(f"empty critique: {rec.get('critique')!r}")
                if not isinstance(rec.get("score"), int) or not 1 <= rec["score"] <= 10:
                    raise UserCallError(f"score {rec.get('score')!r} not an integer in 1..10")
                rec.update(attempts=a, errors=errors, queue_s=round(t1 - t0, 3),
                           call_s=round(time.monotonic() - t1, 3))
                return rec
            except ReplayMissing:
                raise
            except Exception as e:
                errors.append(f"{type(e).__name__}: {e}"[:400])
        if a < env.user_attempts:
            time.sleep(env.user_retry_sleep_s * a)
    raise UserCallError(f"simulated user failed {env.user_attempts} times; last error: {errors[-1]}")


INFRA_TYPES = (UserCallError, RenderError, ConnectionError, TimeoutError, OSError)
INFRA_NAMES = ("JevInfraError", "APIConnectionError", "APITimeoutError", "TimeoutExpired")


BUDGET_STATUS = 402
BUDGET_NAMES = ("BudgetExceeded",)


def budget_refusal(e: BaseException) -> bool:
    seen: set[int] = set()
    x: BaseException | None = e
    while x is not None and id(x) not in seen:
        seen.add(id(x))
        if (isinstance(x, JevError) and x.status == BUDGET_STATUS) or type(x).__name__ in BUDGET_NAMES:
            return True
        x = x.__cause__ or x.__context__
    return False


def failure_kind(e: BaseException) -> str:
    if isinstance(e, INFRA_TYPES) or type(e).__name__ in INFRA_NAMES or budget_refusal(e):
        return "infra"
    return "infra" if failrule.classify(f"{type(e).__name__}: {e}")[0] == "infra" else "method"


def _method_failure(e: Exception, k: int, stage: str, shown: dict | None, fails: list) -> tuple[dict, dict | None, str]:
    if isinstance(e, ReplayMissing) or failure_kind(e) == "infra" or not failrule.active():
        raise e
    fb = "previous_plan" if shown is not None else "empty_room"
    fails.append({"round": k, "stage": stage, "error": f"{type(e).__name__}: {e}"[:600], "fallback": fb})
    if shown is None:
        return {}, None, fb
    return dict(shown["plan"]), shown["pc"], fb


def _empty_room(env: "EpisodeEnv", room: str, seed: int) -> tuple[dict, float]:
    from .reference import room_modes
    t0 = time.monotonic()
    with env.realize_lock:
        scene = env.realize_fn(room, room_modes(room, env.bench_version), seed)
    scene = {**copy.deepcopy(scene), "objects": []}
    meta = scene.setdefault("meta", {})
    meta["fr_fallback"] = {"kind": "empty_room", "rule": failrule.VERSION}
    meta.update(n_objects=0, violations=[], dropped=[])
    return _unified(scene), time.monotonic() - t0


def _realize(env: EpisodeEnv, room: str, plan: dict, seed: int, proc_choices: dict | None = None
             ) -> tuple[dict, float]:
    t0 = time.monotonic()
    with env.realize_lock:
        if proc_choices is None:
            scene = env.realize_fn(room, copy.deepcopy(plan), seed)
        else:
            scene = env.realize_fn(room, copy.deepcopy(plan), seed, proc_choices=copy.deepcopy(proc_choices))
    return _unified(scene), time.monotonic() - t0


def _selector(job: EpisodeJob):
    if os.environ.get("PS2_RENDER_SELECT") != "1":
        return None
    from ..realize.open import select_render
    return select_render.Selector(job.key)


def _unified(scene: dict) -> dict:
    from ..realize import backdrop
    if (scene.get("post") or {}).get("wb_K"):
        return scene
    return backdrop.unify(scene)


def _proc_choices(m: Method, k: int) -> dict | None:
    fn = getattr(m, "proc_choices", None)
    return fn(k) if callable(fn) else None


def _scene_info(scene: dict) -> dict[str, Any]:
    meta = scene.get("meta") or {}
    out = {"n_objects": meta.get("n_objects", len(scene.get("objects") or [])),
           "violations": meta.get("violations"), "dropped": meta.get("dropped"), "realizer": meta.get("realizer")}
    if "schema" in meta:
        out["schema"] = meta["schema"]
    if "counts" in meta:
        out["counts"] = {s: {k: r.get(k) for k in ("target", "before", "after", "ok")} for s, r in meta["counts"].items()}
    return out


def _render(env: EpisodeEnv, scene: dict) -> tuple[dict[str, Any] | None, float]:
    if env.renderer is None:
        return None, 0.0
    t0 = time.monotonic()
    res = env.renderer.render(scene)
    return res.to_dict(), time.monotonic() - t0


def _amr_split(plan: dict, hidden: dict, keys: list[str]) -> float | None:
    sub = {a: hidden[a] for a in keys if a in hidden}
    return bench.amr(plan, sub) if sub else None


def _amr_v5(plans: dict[str, dict], hidden: dict, revealed: list[str], schema: dict) -> dict[str, Any]:
    types = bench.slot_types(schema)
    by_type: dict[str, list[str]] = {}
    for a in hidden:
        by_type.setdefault(types[a], []).append(a)

    def table(keys_of: Callable[[list[str]], list[str]]) -> dict[str, dict[str, float | None]]:
        return {t: {k: _amr_split(p, hidden, keys_of(ks)) for k, p in plans.items()} for t, ks in sorted(by_type.items())}
    return {"amr_by_type": table(lambda ks: ks),
            "amr_by_type_revealed": table(lambda ks: [a for a in ks if a in revealed]),
            "amr_by_type_unrevealed": table(lambda ks: [a for a in ks if a not in revealed]),
            "hidden_slots_by_type": {t: len(ks) for t, ks in sorted(by_type.items())}}


def run_episode(job: EpisodeJob, env: EpisodeEnv) -> dict[str, Any]:
    inst = job.instance
    room = inst["room_type"]
    started = now_iso()
    t_start = time.monotonic()
    if job.bench_version != env.bench_version:
        raise ValueError(f"job is benchmark {job.bench_version!r}, the episode environment {env.bench_version!r}")
    schema = env.load_schema(room)
    check_instance_schema(inst, schema, job.bench_version)
    public = bench.public_view(inst)
    m = env.build_method(job.method, job.K)
    t0 = time.monotonic()
    m.reset(copy.deepcopy(public), copy.deepcopy(schema), job.seed)
    reset_s = time.monotonic() - t0
    user_images = getattr(env.user, "needs_images", True)

    rounds: list[dict[str, Any]] = []
    past: list[dict[str, Any]] = []
    fails: list[dict[str, Any]] = []
    shown: dict[str, Any] | None = None
    sel = _selector(job)
    for k in range(1, job.K + 1):
        t0 = time.monotonic()
        try:
            plan = dict(m.propose(k))
            validate_plan(plan, schema)
            pc, fb = _proc_choices(m, k), None
        except Exception as e:
            plan, pc, fb = _method_failure(e, k, "propose", shown, fails)
        propose_s = time.monotonic() - t0
        if fb == "previous_plan":
            scene, realize_s = shown["scene"], 0.0
        elif fb == "empty_room":
            scene, realize_s = _empty_room(env, room, job.realize_seed)
        elif sel is None:
            scene, realize_s = _realize(env, room, plan, job.realize_seed, pc)
        else:
            scene, realize_s = sel.realize(k, plan, lambda p: _realize(env, room, p, job.realize_seed, pc))
        shown = {"plan": plan, "pc": pc, "scene": scene}
        render, render_s = _render(env, scene) if user_images else (None, 0.0)
        images = [render["paths"][v] for v in render["paths"]] if render else []
        ctx = UserContext(images=images, persona=copy.deepcopy(inst["persona"]),
                          taste_narrative=inst["taste_narrative"], round=k, seed=job.seed,
                          instance_id=job.instance_id, plan=dict(plan), schema=schema, room_type=room,
                          history=list(past))
        t0 = time.monotonic()
        urec = _ask_user(env, ctx)
        user_s = time.monotonic() - t0
        critique, score = urec.pop("critique"), urec.pop("score")
        past.append({"round": k, "critique": critique, "score": score})
        t0 = time.monotonic()
        if getattr(m, "wants_images", False):
            if not render:
                raise RuntimeError(f"method {job.method!r} reads the renders, but round {k} has none "
                                   "(text-only user variant or --no-render)")
            try:
                m.observe(k, dict(plan), critique, score, images=dict(render["paths"]))
            except Exception as e:
                _method_failure(e, k, "observe", shown, fails)
        else:
            try:
                m.observe(k, dict(plan), critique, score)
            except Exception as e:
                _method_failure(e, k, "observe", shown, fails)
        observe_s = time.monotonic() - t0
        rounds.append({
            "round": k, "plan": plan, **({"proc_choices": pc} if pc is not None else {}),
            "plan_hash": plan_hash(plan), "scene_hash": scene_hash(scene),
            "scene": _scene_info(scene), "render": render, "critique": critique, "score": score, "user": urec,
            "timings": {"propose_s": round(propose_s, 3), "realize_s": round(realize_s, 3),
                        "render_s": round(render_s, 3), "user_s": round(user_s, 3),
                        "observe_s": round(observe_s, 3)},
            **({"render_select": sel.log.get(k)} if sel is not None else {})})

    t0 = time.monotonic()
    try:
        final = dict(m.propose(job.K + 1))
        validate_plan(final, schema)
        pc, fb = _proc_choices(m, job.K + 1), None
    except Exception as e:
        final, pc, fb = _method_failure(e, job.K + 1, "final", shown, fails)
    final_propose_s = time.monotonic() - t0
    if fb == "previous_plan":
        scene, realize_s = shown["scene"], 0.0
    elif fb == "empty_room":
        scene, realize_s = _empty_room(env, room, job.realize_seed)
    elif sel is None:
        scene, realize_s = _realize(env, room, final, job.realize_seed, pc)
    else:
        scene, realize_s = sel.realize(job.K + 1, final, lambda p: _realize(env, room, p, job.realize_seed, pc))
    render, render_s = _render(env, scene)
    final_rec = {"plan": final, **({"proc_choices": pc} if pc is not None else {}),
                 "plan_hash": plan_hash(final), "scene_hash": scene_hash(scene),
                 "scene": _scene_info(scene), "render": render,
                 "timings": {"propose_s": round(final_propose_s, 3), "realize_s": round(realize_s, 3),
                             "render_s": round(render_s, 3)},
                 **({"render_select": sel.log.get(job.K + 1)} if sel is not None else {})}
    stats = m.stats().to_dict()
    trace = m.trace()
    total_s = time.monotonic() - t_start
    fail_rule = {"version": failrule.VERSION if failrule.active() else "old", "n_failed_rounds": len({f["round"] for f in fails}),
                 "failures": fails, "final_fallback": fb}


    hidden = inst["hidden_profile"]
    revealed = [a for a in (inst.get("revealed_attributes") or []) if a in hidden]
    unrevealed = [a for a in hidden if a not in revealed]
    plans = {f"round_{r['round']}": r["plan"] for r in rounds}
    plans["final"] = final
    amr = {k: bench.amr(p, hidden) for k, p in plans.items()}
    amr_rev = {k: _amr_split(p, hidden, revealed) for k, p in plans.items()}
    amr_unrev = {k: _amr_split(p, hidden, unrevealed) for k, p in plans.items()}

    renders = [r["render"] for r in rounds if r["render"]] + ([render] if render else [])
    method_s = reset_s + sum(r["timings"]["propose_s"] + r["timings"]["observe_s"] for r in rounds) + final_propose_s
    return {
        "format": FORMAT, "key": job.key, "status": "complete", "fingerprint": job.fingerprint_hash(),
        "config": job.fingerprint(),
        "bench_version": job.bench_version,
        "instance_id": job.instance_id, "split": inst.get("split"), "room_type": room,
        "profile_id": inst.get("profile_id"), "revealed_attributes": revealed,
        "method": {**job.method.config(), "class": registry.class_path(m), "method_name": getattr(m, "name", None)},
        "seed": job.seed, "user_variant": job.user_variant,
        "user": env.user.describe() if hasattr(env.user, "describe") else {"variant": job.user_variant},
        "render_preset": {"name": job.render_preset, **env.preset_info}, "K": job.K, "realize_seed": job.realize_seed,
        "rounds": rounds, "final": final_rec,
        "amr": amr, "amr_revealed": amr_rev, "amr_unrevealed": amr_unrev,
        **(_amr_v5(plans, hidden, revealed, schema) if job.bench_version in bench.V5_FAMILY else {}),
        "stats": stats, "trace": trace, "fail_rule": fail_rule,
        "user_totals": {
            "calls": len(rounds), "attempts": sum(r["user"].get("attempts", 1) for r in rounds),
            "prompt_tokens": sum(int(r["user"].get("prompt_tokens") or 0) for r in rounds),
            "completion_tokens": sum(int(r["user"].get("completion_tokens") or 0) for r in rounds),
            "latency_s": round(sum(float(r["user"].get("latency_s") or 0.0) for r in rounds), 3),
            "at_char_cap": sum(bool(r["user"].get("at_char_cap")) for r in rounds)},
        "render_totals": {"requests": len(renders),
                          "rendered": sum(x["source"] == "rendered" for x in renders),
                          "disk_hits": sum(x["source"] == "disk" for x in renders),
                          "inflight_joins": sum(x["source"] == "inflight" for x in renders),
                          "wait_s": round(sum(x["wait_s"] for x in renders), 3)},
        "timings": {"started_at": started, "finished_at": now_iso(), "total_s": round(total_s, 3),
                    "reset_s": round(reset_s, 3), "method_s": round(method_s, 3),
                    "realize_s": round(sum(r["timings"]["realize_s"] for r in rounds) + realize_s, 3),
                    "render_s": round(sum(r["timings"]["render_s"] for r in rounds) + render_s, 3),
                    "user_s": round(sum(r["timings"]["user_s"] for r in rounds), 3)},
        "versions": {**env.versions, "realizer": _scene_info(scene)["realizer"]},
    }
