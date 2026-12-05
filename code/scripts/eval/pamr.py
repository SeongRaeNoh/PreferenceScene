from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

W = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(W / "code"))
from ps2 import bench
from ps2.eval import fidelity

VIEWS = ["cutaway", "eye_A"]


def gold_id(profile_id: str, version: str) -> str:
    return f"gold/{profile_id}" if version == "v2" else f"gold/{version}/{profile_id}"


def setup_version(requested: str | None, data: dict) -> str:
    found = {rec.get("bench_version", "v2") for d in data.values() for rec in d.values()}
    if len(found) > 1:
        raise SystemExit(f"episodes of several benchmark versions {sorted(found)}; give runs of one version")
    v = requested or (found.pop() if found else bench.bench_version())
    if found and v not in found:
        raise SystemExit(f"--bench-version {v} but the episodes are benchmark {sorted(found)}")
    bench.set_version(v)
    fidelity.set_schema(v)
    print(f"[pamr] benchmark {v}; judge prompt version {fidelity.PROMPT_VERSION}", flush=True)
    return v


def load_episodes(runs: list[str], labels: list[str] | None) -> dict[str, dict[tuple, dict]]:
    out: dict[str, dict[tuple, dict]] = defaultdict(dict)
    for r in runs:
        for mdir in sorted(p for p in (Path(r) / "episodes").iterdir() if p.is_dir()):
            if labels is not None and mdir.name not in labels:
                continue
            for f in sorted(mdir.glob("*.json")):
                if f.name.endswith(".failed.json"):
                    continue
                rec = json.loads(f.read_text(encoding="utf-8"))
                if rec.get("status") == "complete":
                    out[mdir.name].setdefault((rec["instance_id"], int(rec["seed"]), rec.get("user_variant", "")), rec)
    return out


def final_item(rec: dict) -> dict | None:
    rd = rec["final"].get("render") or {}
    paths = rd.get("paths") or {}
    if not all(v in paths for v in VIEWS):
        return None
    return {"id": rd["scene_id"], "room": rec["room_type"], "plan": rec["final"]["plan"],
            "images": [paths[v] for v in VIEWS]}


def gold_items(instance_ids: set[str], preset: str, version: str = "v2", lock_path: str | None = None) -> list[dict]:
    from ps2.runner.episode import make_realize
    from ps2.runner.render import RenderService
    realize = make_realize(version)
    by_profile: dict[str, dict] = {}
    for iid in sorted(instance_ids):
        inst = bench.load_instance(iid, version=version)
        by_profile.setdefault(inst["profile_id"], inst)
    svc = RenderService(preset, cache_root=W / "runs" / "runner_render_cache", run_tag="pamr_gold",
                        max_batch_size=24, log_path=W / "runs" / "runner_render_cache" / "pamr_gold_batches.jsonl",
                        lock_path=lock_path)
    jobs = [(pid, inst, realize(inst["room_type"], dict(inst["hidden_profile"]), 0))
            for pid, inst in sorted(by_profile.items())]
    try:
        with ThreadPoolExecutor(len(jobs) or 1) as ex:
            res = list(ex.map(lambda j: svc.render(j[2]), jobs))
    finally:
        svc.close()
    return [{"id": gold_id(pid, version), "room": inst["room_type"], "plan": dict(inst["hidden_profile"]),
             "images": [r.paths[v] for v in VIEWS]} for (pid, inst, _), r in zip(jobs, res)]


def bootstrap(per_inst: dict[str, list[float]], B: int = 10000, seed: int = 0) -> dict:
    keys = sorted(per_inst)
    v = np.array([np.mean(per_inst[k]) for k in keys], dtype=float)
    if len(v) == 0:
        return {"mean": None, "ci95": [None, None], "n_instances": 0}
    rng = np.random.default_rng(seed)
    bs = v[rng.integers(len(v), size=(B, len(v)))].mean(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return {"mean": round(float(v.mean()), 4), "ci95": [round(float(lo), 4), round(float(hi), 4)],
            "n_instances": len(v)}


def answers_by_scene(out: Path) -> dict[str, dict[str, list[str | None]]]:
    rows = [json.loads(x) for x in (out / "answers.jsonl").read_text().splitlines() if x.strip()]
    rows = [r for r in rows if r["model"] == fidelity.llm.ENDPOINTS["judge"].model
            and r["prompt_version"] == fidelity.PROMPT_VERSION]
    last = {}
    for r in rows:
        last[r["id"]] = r["img_sig"]
    got: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["img_sig"] == last[r["id"]]:
            got[r["id"]][r["attr"]].append(r["chosen"])
    return got


def score(chosen: dict[str, list], target: dict[str, str]) -> float | None:
    if set(chosen) != set(target) or any(len(v) != len(fidelity.ORDERS) for v in chosen.values()):
        return None
    return float(np.mean([np.mean([c == target[a] for c in chosen[a]]) for a in target]))


def cmd_ask(a) -> None:
    data = load_episodes(a.runs, a.methods) if not a.gold_only else {}
    ver = setup_version(a.bench_version, data)
    items, seen = [], set()
    for lab in sorted(data):
        for rec in data[lab].values():
            it = final_item(rec)
            if it is None or it["id"] in seen:
                continue
            seen.add(it["id"])
            items.append(it)
    print(f"[pamr] {len(items)} distinct final scenes from {sum(len(d) for d in data.values())} episodes", flush=True)
    if a.gold or a.gold_only:
        iids = {k[0] for d in data.values() for k in d}
        if a.gold_split:
            iids |= {x["instance_id"] for x in bench.load_instances(a.gold_split, version=ver)
                     if not a.gold_rooms or x["room_type"] in a.gold_rooms}
        g = gold_items(iids, a.preset, ver, a.render_lock)
        print(f"[pamr] {len(g)} gold scenes (hidden profiles)", flush=True)
        items += g
    if a.render_only:
        print(f"[pamr] --render-only: {len(items)} scenes ready, no judge call", flush=True)
        return
    fidelity.run(items, Path(a.out), VIEWS, parallel=a.parallel, role="judge")


def cmd_report(a) -> dict:
    out = Path(a.out)
    labels = a.methods
    data = load_episodes(a.runs, labels)
    ver = setup_version(a.bench_version, data)
    got = answers_by_scene(out)
    for lab in labels:
        if lab not in data:
            raise SystemExit(f"method {lab!r} has no complete episodes in {a.runs}")
    keep = lambda k: (not a.id_re or re.search(a.id_re, k[0])) and (not a.id_not_re or not re.search(a.id_not_re, k[0]))
    data = {lab: {k: v for k, v in d.items() if keep(k)} for lab, d in data.items()}
    gold_of: dict[str, dict] = {}
    per_key: dict[str, dict[tuple, tuple[float, float]]] = {}
    unread = defaultdict(int)
    for lab in labels:
        per_key[lab] = {}
        for k, rec in data[lab].items():
            it = final_item(rec)
            if it is None or it["id"] not in got:
                unread[lab] += 1
                continue
            if k[0] not in gold_of:
                gold_of[k[0]] = bench.load_instance(k[0], version=ver)["hidden_profile"]
            p = score(got[it["id"]], gold_of[k[0]])
            rb = score(got[it["id"]], rec["final"]["plan"])
            if p is None:
                unread[lab] += 1
                continue
            per_key[lab][k] = (p, rb)
    keys = set.intersection(*(set(per_key[lab]) for lab in labels))
    res: dict = {"runs": a.runs, "out": str(out), "bench_version": ver, "judge_prompt_version": fidelity.PROMPT_VERSION,
                 "n_matched": len(keys), "unread": dict(unread), "methods": {}}
    per_inst_m = {}
    for lab in labels:
        pi, rbi = defaultdict(list), defaultdict(list)
        for k in keys:
            pi[k[0]].append(per_key[lab][k][0])
            rbi[k[0]].append(per_key[lab][k][1])
        per_inst_m[lab] = pi
        res["methods"][lab] = {"n_episodes": len(keys), "pamr": bootstrap(pi), "read_back": bootstrap(rbi)}
    if a.ref:
        for lab in labels:
            if lab == a.ref:
                continue
            d = {i: [np.mean(v) - np.mean(per_inst_m[a.ref][i])] for i, v in per_inst_m[lab].items()}
            res["methods"][lab]["pamr_minus_ref"] = {"ref": a.ref, **bootstrap(d)}

    gi = defaultdict(list)
    for iid in {k[0] for k in keys}:
        pid = bench.load_instance(iid, version=ver)["profile_id"]
        if gold_id(pid, ver) in got:
            s = score(got[gold_id(pid, ver)], gold_of[iid])
            if s is not None:
                gi[iid].append(s)
    res["gold"] = bootstrap(gi)
    print(f"matched episodes: {len(keys)}; episodes without judge answers: {dict(unread)}")
    print("| method | n | pAMR [95% CI] | read-back | pAMR minus ref [95% CI] |")
    print("|---|---|---|---|---|")
    for lab in labels:
        m = res["methods"][lab]
        p, rb = m["pamr"], m["read_back"]
        d = m.get("pamr_minus_ref")
        ds = f"{100 * d['mean']:+.1f} [{100 * d['ci95'][0]:+.1f}, {100 * d['ci95'][1]:+.1f}]" if d else "ref"
        print(f"| {lab} | {m['n_episodes']} | {p['mean']:.3f} [{p['ci95'][0]:.3f}, {p['ci95'][1]:.3f}] | "
              f"{rb['mean']:.3f} | {ds} |")
    g = res["gold"]
    if g["mean"] is not None:
        print(f"| hidden profile G* rendered (reference) | {g['n_instances']} inst. | {g['mean']:.3f} "
              f"[{g['ci95'][0]:.3f}, {g['ci95'][1]:.3f}] | - | - |")
    if a.save:
        (out / f"report_{a.save}.json").write_text(json.dumps(res, indent=1))
    return res


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("ask")
    q.add_argument("--runs", nargs="+", required=True)
    q.add_argument("--out", required=True)
    q.add_argument("--methods", nargs="*", default=None)
    q.add_argument("--gold", action="store_true")
    q.add_argument("--gold-only", action="store_true", help="only the renders of the hidden profiles")
    q.add_argument("--gold-split", default=None, help="also the hidden profiles of this bench split (dev, test)")
    q.add_argument("--gold-rooms", nargs="*", default=None, help="with --gold-split: only these rooms")
    q.add_argument("--preset", default="gpu_final")
    q.add_argument("--parallel", type=int, default=24)
    q.add_argument("--bench-version", default=None, choices=sorted(bench.VERSIONS))
    q.add_argument("--render-lock", default=None, help="flock file held during each gold render batch")
    q.add_argument("--render-only", action="store_true", help="render the gold scenes, ask no judge")
    r = sub.add_parser("report")
    r.add_argument("--runs", nargs="+", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--methods", nargs="+", required=True)
    r.add_argument("--ref", default=None)
    r.add_argument("--id-re", default=None)
    r.add_argument("--id-not-re", default=None)
    r.add_argument("--save", default=None)
    r.add_argument("--bench-version", default=None, choices=sorted(bench.VERSIONS))
    a = ap.parse_args(argv)
    cmd_ask(a) if a.cmd == "ask" else cmd_report(a)


if __name__ == "__main__":
    main()
