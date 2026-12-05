from __future__ import annotations

import argparse
import hashlib
import json
import random
import string
import sys
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

W = Path(__file__).resolve().parents[3]
if str(W / "code") not in sys.path:
    sys.path.insert(0, str(W / "code"))
from ps2 import llm

SCHEMA_DIR = W / "bench" / "schema_v2"
PROMPT_VERSION = "fid-1"
ORDERS = ("given", "reversed")
VIEW_TEXT = {
    "cutaway": "a cutaway view from above (the walls and the ceiling nearest the camera are removed so that the "
               "inside of the room is visible)",
    "eye_A": "a view from inside the room at eye level",
}
JEV_PROMPT_VERSION = "fid-jev-1"
JEV_STATE_KEY = {"cutaway": "cutaway_view", "eye_A": "eye_level_view"}
JEV_PRICE_PER_TOKEN = 0.042e-6


def set_schema(ver: str) -> None:
    global SCHEMA_DIR, PROMPT_VERSION, JEV_PROMPT_VERSION
    SCHEMA_DIR = W / "bench" / ("schema_v2" if ver == "v2" else "schema_v3" if ver.startswith("v4") else f"schema_{ver}")
    PROMPT_VERSION = "fid-1" if ver == "v2" else f"fid-2-{ver}"
    JEV_PROMPT_VERSION = "fid-jev-1" if ver == "v2" else f"fid-jev-2-{ver}"


VIEW_TEXT_SPLIT = {
    "cutaway": VIEW_TEXT["cutaway"] + ", lit by the same neutral daylight in every room with all lamps switched off, so "
               "it shows colours and materials but not the room's own lighting",
    "eye_A": VIEW_TEXT["eye_A"] + ", lit by the room's own lighting",
}


def set_protocol(protocol: str) -> None:
    global VIEW_TEXT, PROMPT_VERSION, JEV_PROMPT_VERSION
    if protocol == "current":
        return
    if protocol != "split":
        raise ValueError(f"unknown render protocol {protocol!r}")
    VIEW_TEXT = dict(VIEW_TEXT_SPLIT)
    PROMPT_VERSION += "-split"
    JEV_PROMPT_VERSION += "-split"


def load_schema(room: str) -> tuple[dict[str, list[str]], dict[str, dict[str, str]]]:
    s = json.loads((SCHEMA_DIR / f"{room}.json").read_text())
    return s["attributes"], s["descriptions"]


def definition(room: str, attr: str) -> str | None:
    s = json.loads((SCHEMA_DIR / f"{room}.json").read_text())
    return (s.get("definitions") or {}).get(attr)


def label_of(room: str, attr: str) -> str:
    d = definition(room, attr)
    label = attr.replace("_", " ")
    return f"{label} ({d[0].lower() + d[1:].rstrip('.')})" if d else label


def options(room: str, attr: str, order: str) -> list[str]:
    vals = list(load_schema(room)[0][attr])
    return vals if order == "given" else vals[::-1]


def question_text(room: str, attr: str, order: str, views: list[str]) -> tuple[str, list[str], list[str]]:
    attrs, desc = load_schema(room)
    vals = options(room, attr, order)
    letters = list(string.ascii_uppercase[:len(vals)])
    if len(views) == 1:
        intro = f"The image shows one room: {VIEW_TEXT.get(views[0], views[0])}."
    else:
        intro = (f"The {len(views)} images show the same room. " +
                 " ".join(f"Image {i + 1} is {VIEW_TEXT.get(v, v)}." for i, v in enumerate(views)))
    label = label_of(room, attr)
    lines = [intro, f"Question: which option best describes the room's {label}?"]
    lines += [f"{l}. {v}: {desc[attr][v]}" for l, v in zip(letters, vals)]
    lines.append("Answer with the letter of the best option.")
    return "\n".join(lines), letters, vals


def _sha1(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


def _key(row: dict) -> tuple:
    return (row["id"], row["img_sig"], row["attr"], row["order"], row["prompt_version"], row["model"])


def load_items(manifest: Path, renders: Path | None, views: list[str], ids: list[str] | None) -> list[dict]:
    m = json.loads(Path(manifest).read_text())
    items = []
    if isinstance(m, dict):
        for sid, rec in m.items():
            items.append({"id": sid, "room": rec["room"], "plan": rec["plan"],
                          "images": [str(Path(renders) / sid / f"{v}.png") for v in views]})
    else:
        items = [dict(x) for x in m]
    if ids:
        keep = set(ids)
        items = [x for x in items if x["id"] in keep]
    return items


def jev_request(room: str, views: list[str], refs: list[str]) -> tuple[dict, dict]:
    attrs, desc = load_schema(room)
    keys = [JEV_STATE_KEY.get(v, f"view_{v}") for v in views]
    state = {k: r for k, r in zip(keys, refs)}
    if len(views) == 1:
        ctx = f"`{keys[0]}` shows one room: {VIEW_TEXT.get(views[0], views[0])}."
    else:
        ctx = (f"The {len(views)} images in the state show the same room. " +
               " ".join(f"`{k}` is {VIEW_TEXT.get(v, v)}." for k, v in zip(keys, views)))
    qs = {}
    for attr in attrs:
        label = label_of(room, attr)
        for order in ORDERS:
            qs[f"fid:{attr}:{order}"] = {
                "type": "choice",
                "instructions": {"question": f"Which option best describes the room's {label}?", "context": ctx},
                "criteria": {v: desc[attr][v] for v in options(room, attr, order)}}
    return state, qs


def run_jev(items: list[dict], out: Path, views: list[str], model: str, url: str, parallel: int = 6,
            max_side: int = 1568, tag: str = "ps2.fid.jev") -> list[dict]:
    from ps2 import jev

    out.mkdir(parents=True, exist_ok=True)
    ans_path, req_path = out / "answers.jsonl", out / "requests.jsonl"
    done: dict[tuple, dict] = {}
    if ans_path.exists():
        for line in ans_path.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                done[_key(r)] = r
    client = jev.JevClient(url=url, timeout=150.0, model=model)
    rows, todo, missing = [], [], []
    for it in items:
        paths = [Path(p) for p in it["images"]]
        if not all(p.exists() for p in paths):
            missing.append(it["id"])
            continue
        it["img_sig"] = hashlib.sha1("|".join(_sha1(p) for p in paths).encode()).hexdigest()[:16]
        ks = [(it["id"], it["img_sig"], a, o, JEV_PROMPT_VERSION, model) for a in load_schema(it["room"])[0]
              for o in ORDERS]
        if all(k in done for k in ks):
            rows += [done[k] for k in ks]
        else:
            todo.append(it)
    if missing:
        print(f"[fidelity/jev] {len(missing)} scenes without renders skipped: {missing[:8]}", flush=True)
    print(f"[fidelity/jev] {model}: {len(rows)} answers reused, {len(todo)} scenes to ask", flush=True)
    lock = threading.Lock()

    def ask(it):
        refs, assets, infos = [], {}, []
        for p in it["images"]:
            ref, asset, info = jev.image_asset(p, fmt="png", max_side=max_side)
            refs.append(ref)
            assets[ref] = asset
            infos.append(info)
        state, qs = jev_request(it["room"], views, refs)
        rep = client.ask(state, qs, tag=tag, assets=assets)
        new = []
        for qid, q in qs.items():
            _, attr, order = qid.split(":")
            vals = list(q["criteria"])
            a = rep.answers[qid]
            probs = {v: float((a.get("probabilities") or {}).get(v, 0.0)) for v in vals}
            chosen = max(vals, key=lambda v: probs[v]) if any(probs.values()) else a.get("choice")
            true = it["plan"][attr]
            new.append({"id": it["id"], "room": it["room"], "attr": attr, "order": order, "true": true,
                        "chosen": chosen, "correct": chosen == true,
                        "letter": string.ascii_uppercase[vals.index(chosen)] if chosen in vals else None,
                        "options": vals, "img_sig": it["img_sig"], "views": views,
                        "prompt_version": JEV_PROMPT_VERSION, "model": model, "lat_s": round(rep.latency_s, 3),
                        "prompt_tokens": round(rep.input_tokens / len(qs), 1), "probs": probs,
                        "p_true": probs.get(true), "jev_choice": a.get("choice"),
                        "confidence": a.get("confidence"), "request_input_tokens": rep.input_tokens})
        rec = {"id": it["id"], "model": model, "img_sig": it["img_sig"], **rep.record(),
               "images": [{k: x[k] for k in ("src_size", "sent_size", "format", "bytes")} for x in infos]}
        return new, rec

    t0 = time.monotonic()
    if todo:
        with ThreadPoolExecutor(parallel) as ex, ans_path.open("a") as fh, req_path.open("a") as fr:
            for i, (new, rec) in enumerate(ex.map(ask, todo)):
                with lock:
                    for row in new:
                        fh.write(json.dumps(row) + "\n")
                    fr.write(json.dumps(rec) + "\n")
                    fh.flush()
                    fr.flush()
                rows += new
                if (i + 1) % 16 == 0:
                    print(f"[fidelity/jev] {i + 1}/{len(todo)} scenes, {time.monotonic() - t0:.0f} s", flush=True)
    keep = {(it["id"], it["img_sig"]) for it in items if "img_sig" in it}
    rows = [r for r in rows if (r["id"], r["img_sig"]) in keep]
    (out / "run_info.json").write_text(json.dumps({
        "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "n_scenes": len(keep), "n_rows": len(rows),
        "asked_scenes": len(todo), "wall_s": round(time.monotonic() - t0, 1), "views": views, "max_side": max_side,
        "prompt_version": JEV_PROMPT_VERSION, "endpoint": {"role": "jev", "url": url, "model": model},
        "meter": client.meter.snapshot(), "missing": missing}, indent=1))
    return rows


def jev_request_stats(out: Path) -> dict:
    last: dict[tuple, dict] = {}
    p = out / "requests.jsonl"
    if p.exists():
        for line in p.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                last[(r["id"], r["model"])] = r
    rs = list(last.values())
    if not rs:
        return {}

    def q(xs, f):
        xs = sorted(xs)
        return xs[min(len(xs) - 1, int(f * len(xs)))]
    toks = [r["input_tokens"] for r in rs]
    lat = [r["latency_s"] for r in rs if r["cache"] != "hit"]
    return {"requests": len(rs), "misses": sum(r["cache"] != "hit" for r in rs),
            "input_tokens_per_scene": {"mean": round(sum(toks) / len(toks), 1), "min": min(toks), "max": max(toks)},
            "usd_per_scene": round(sum(toks) / len(toks) * JEV_PRICE_PER_TOKEN, 6),
            "usd_total_at_list_price": round(sum(toks) * JEV_PRICE_PER_TOKEN, 5),
            "latency_s_misses": ({"p50": q(lat, 0.5), "p95": q(lat, 0.95), "max": max(lat), "n": len(lat)}
                                 if lat else None),
            "sent_sizes": sorted({tuple(x["sent_size"]) for r in rs for x in r["images"]})}


def run(items: list[dict], out: Path, views: list[str], parallel: int = 24, max_side: int = 1024,
        role: str = "judge") -> list[dict]:
    out.mkdir(parents=True, exist_ok=True)
    ans_path = out / "answers.jsonl"
    done: dict[tuple, dict] = {}
    if ans_path.exists():
        for line in ans_path.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                done[_key(r)] = r
    model = llm.ENDPOINTS[role].model
    todo, rows, missing = [], [], []
    for it in items:
        paths = [Path(p) for p in it["images"]]
        if not all(p.exists() for p in paths):
            missing.append(it["id"])
            continue
        sig = hashlib.sha1("|".join(_sha1(p) for p in paths).encode()).hexdigest()[:16]
        it["img_sig"] = sig
        for attr in load_schema(it["room"])[0]:
            for order in ORDERS:
                k = (it["id"], sig, attr, order, PROMPT_VERSION, model)
                if k in done:
                    rows.append(done[k])
                else:
                    todo.append((it, attr, order))
    if missing:
        print(f"[fidelity] {len(missing)} scenes without renders skipped: {missing[:8]}", flush=True)
    print(f"[fidelity] {len(rows)} answers reused, {len(todo)} to ask", flush=True)
    parts_cache: dict[str, list[dict]] = {}
    lock = threading.Lock()

    def parts(it):
        with lock:
            if it["id"] not in parts_cache:
                parts_cache[it["id"]] = [llm.image_part(p, max_side=max_side) for p in it["images"]]
            return parts_cache[it["id"]]

    def ask(job):
        it, attr, order = job
        text, letters, vals = question_text(it["room"], attr, order, views)
        content = parts(it) + [{"type": "text", "text": text}]
        res = llm.chat(role, [{"role": "user", "content": content}], max_tokens=2, seed=0, temperature=0.0,
                       structured_outputs={"choice": letters}, logprobs=True, top_logprobs=min(len(letters), 20))
        letter = res.content.strip()[:1]
        chosen = vals[letters.index(letter)] if letter in letters else None
        true = it["plan"][attr]
        row = {"id": it["id"], "room": it["room"], "attr": attr, "order": order, "true": true, "chosen": chosen,
               "correct": chosen == true, "letter": letter, "options": vals, "img_sig": it["img_sig"],
               "views": views, "prompt_version": PROMPT_VERSION, "model": model, "lat_s": round(res.latency_s, 3),
               "prompt_tokens": res.prompt_tokens}
        return row

    t0 = time.monotonic()
    if todo:
        with ThreadPoolExecutor(parallel) as ex, ans_path.open("a") as fh:
            for i, row in enumerate(ex.map(ask, todo)):
                fh.write(json.dumps(row) + "\n")
                rows.append(row)
                if (i + 1) % 200 == 0:
                    fh.flush()
                    print(f"[fidelity] {i + 1}/{len(todo)} asked, {time.monotonic() - t0:.0f} s", flush=True)
    keep = {(it["id"], it["img_sig"]) for it in items if "img_sig" in it}
    rows = [r for r in rows if (r["id"], r["img_sig"]) in keep]
    (out / "run_info.json").write_text(json.dumps({
        "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "n_scenes": len(keep), "n_rows": len(rows),
        "asked": len(todo), "wall_s": round(time.monotonic() - t0, 1), "views": views, "max_side": max_side,
        "prompt_version": PROMPT_VERSION, "endpoint": vars(llm.ENDPOINTS[role]), "missing": missing}, indent=1))
    return rows


def summarize(rows: list[dict], n_boot: int = 2000) -> dict:
    by_q: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        by_q[(r["room"], r["id"], r["attr"])].append(r)
    q_score = {q: sum(x["correct"] for x in rs) / len(rs) for q, rs in by_q.items()}
    q_true = {q: rs[0]["true"] for q, rs in by_q.items()}
    consistent = [len({x["chosen"] for x in rs}) == 1 for rs in by_q.values() if len(rs) == 2]
    pos = Counter(r["options"].index(r["chosen"]) if r["chosen"] in r["options"] else -1 for r in rows)
    scene_scores: dict[str, list[float]] = defaultdict(list)
    for (room, sid, attr), s in q_score.items():
        scene_scores[sid].append(s)
    scene_mean = {sid: sum(v) / len(v) for sid, v in scene_scores.items()}
    overall = sum(q_score.values()) / max(1, len(q_score))
    rng = random.Random(0)
    sids = sorted(scene_scores)
    boots = []
    for _ in range(n_boot if sids else 0):
        samp = [rng.choice(sids) for _ in sids]
        tot = sum(sum(scene_scores[s]) for s in samp)
        cnt = sum(len(scene_scores[s]) for s in samp)
        boots.append(tot / cnt)
    boots.sort()
    ci = [boots[int(0.025 * len(boots))], boots[int(0.975 * len(boots)) - 1]] if boots else None
    per_ra: dict[str, dict] = {}
    rooms: dict[str, list[float]] = defaultdict(list)
    for (room, sid, attr), s in q_score.items():
        rooms[room].append(s)
        d = per_ra.setdefault(f"{room}/{attr}", {"room": room, "attr": attr, "scores": [], "values": defaultdict(list),
                                                 "confusion": defaultdict(Counter)})
        d["scores"].append(s)
        d["values"][q_true[(room, sid, attr)]].append(s)
        for x in by_q[(room, sid, attr)]:
            d["confusion"][x["true"]][str(x["chosen"])] += 1
    out_ra = {}
    for k, d in sorted(per_ra.items()):
        vals = load_schema(d["room"])[0][d["attr"]]
        out_ra[k] = {"room": d["room"], "attr": d["attr"], "acc": round(sum(d["scores"]) / len(d["scores"]), 4),
                     "n": len(d["scores"]), "chance": round(1 / len(vals), 4),
                     "per_value": {v: {"acc": round(sum(s) / len(s), 4), "n": len(s)} for v, s in d["values"].items()},
                     "confusion": {t: dict(c) for t, c in d["confusion"].items()}}
    p_true = [r["p_true"] for r in rows if r.get("p_true") is not None]
    return {"overall": {"acc": round(overall, 4), "ci95_scenes": [round(x, 4) for x in ci] if ci else None,
                        "n_questions": len(q_score), "n_scenes": len(scene_scores),
                        "order_consistency": round(sum(consistent) / max(1, len(consistent)), 4),
                        "chosen_position": {str(k): v for k, v in sorted(pos.items())},
                        "min_attr": min(((v["acc"], k) for k, v in out_ra.items()), default=None),
                        "models": sorted({str(r.get("model")) for r in rows}),
                        "prompt_versions": sorted({str(r.get("prompt_version")) for r in rows}),

                        "mean_p_true": round(sum(p_true) / len(p_true), 4) if p_true and len(p_true) == len(rows)
                        else None},
            "per_room": {r: {"acc": round(sum(v) / len(v), 4), "n_questions": len(v)} for r, v in sorted(rooms.items())},
            "per_scene": {s: round(v, 4) for s, v in sorted(scene_mean.items())},
            "per_room_attr": out_ra}


def write_tables(summary: dict, out: Path, before: dict | None = None) -> str:
    o = summary["overall"]

    who = ", ".join(o.get("models") or [llm.ENDPOINTS['judge'].model])
    pv = ", ".join(o.get("prompt_versions") or [PROMPT_VERSION])
    L = [f"# Realization fidelity ({pv}, reader {who})", "",
         f"Overall accuracy {o['acc']:.3f} (95% bootstrap CI over scenes {o['ci95_scenes']}); "
         f"{o['n_questions']} questions on {o['n_scenes']} scenes; order consistency {o['order_consistency']:.3f}; "
         f"chosen option position counts {o['chosen_position']}.", ""]
    if o.get("mean_p_true") is not None:
        L += [f"Mean JEV probability on the true value (over question x order rows): {o['mean_p_true']:.3f}.", ""]
    jr = summary.get("jev_requests")
    if jr:
        L += [f"JEV requests: {jr['requests']} (one per scene; {jr['misses']} billed in the last run), input tokens per "
              f"scene mean {jr['input_tokens_per_scene']['mean']:.0f} (min {jr['input_tokens_per_scene']['min']}, "
              f"max {jr['input_tokens_per_scene']['max']}), ${jr['usd_per_scene']:.5f} per scene at list price, "
              f"latency of billed requests {jr['latency_s_misses']}; image sizes sent {jr['sent_sizes']}.", ""]
    if before:
        b = before["overall"]
        L += [f"Before: {b['acc']:.3f} (CI {b['ci95_scenes']}).", ""]
    L += ["| room | accuracy | attributes < 0.60 |" + (" before |" if before else ""),
          "|---|---|---|" + ("---|" if before else "")]
    for room, v in summary["per_room"].items():
        low = [f"{d['attr']} {d['acc']:.2f}" for d in summary["per_room_attr"].values()
               if d["room"] == room and d["acc"] < 0.6]
        extra = f" {before['per_room'].get(room, {}).get('acc', float('nan')):.3f} |" if before else ""
        L.append(f"| {room} | {v['acc']:.3f} | {', '.join(low) or '-'} |{extra}")
    for room in summary["per_room"]:
        L += ["", f"## {room}", "", "| attribute | chance | accuracy | n |" + (" before |" if before else "") +
              " per value: accuracy (n) | most frequent wrong answers (true -> chosen: count) |",
              "|---|---|---|---|" + ("---|" if before else "") + "---|---|"]
        for k, d in summary["per_room_attr"].items():
            if d["room"] != room:
                continue
            pv = "; ".join(f"{v} {x['acc']:.2f} ({x['n']})" for v, x in sorted(d["per_value"].items()))
            wrong = Counter()
            for t, c in d["confusion"].items():
                for ch, n in c.items():
                    if ch != t:
                        wrong[(t, ch)] += n
            wr = "; ".join(f"{t} -> {ch}: {n}" for (t, ch), n in wrong.most_common(3))
            bb = ""
            if before:
                x = before["per_room_attr"].get(k)
                bb = f" {x['acc']:.2f} |" if x else " - |"
            L.append(f"| {d['attr']} | {d['chance']:.2f} | {d['acc']:.2f} | {d['n']} |{bb} {pv} | {wr or '-'} |")
    text = "\n".join(L) + "\n"
    (out / "table.md").write_text(text)
    return text


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--manifest", required=True)
    r.add_argument("--renders")
    r.add_argument("--out", required=True)
    r.add_argument("--ids", nargs="*")
    r.add_argument("--views", default="cutaway,eye_A")
    r.add_argument("--parallel", type=int, default=24)
    r.add_argument("--compare")
    r.add_argument("--role", default="judge", choices=["judge", "user", "llm", "jev"])
    r.add_argument("--jev-model", default="jev-1.13.0", help="--role jev: jev-1.13.0 or jev-1.14.0")
    r.add_argument("--jev-url", default="", help="--role jev: relay URL; empty: the TypeSafe API with TYPESAFE_API_KEY")
    r.add_argument("--schema", default="v2", help="v7: v2 (default) or v3 (bench/schema_v3, definitions in the question)")
    r.add_argument("--protocol", default="current", choices=["current", "split"],
                   help="T5c: render protocol of the scenes (split = neutral cutaway; changes the view texts)")
    p = sub.add_parser("report")
    p.add_argument("out")
    p.add_argument("--compare")
    p.add_argument("--schema", default="v2")
    a = ap.parse_args(argv)
    set_schema(a.schema)
    if a.cmd == "run":
        set_protocol(a.protocol)
    out = Path(a.out)
    if a.cmd == "run":
        views = a.views.split(",")
        items = load_items(Path(a.manifest), Path(a.renders) if a.renders else None, views, a.ids)
        if a.role == "jev":
            rows = run_jev(items, out, views, a.jev_model, a.jev_url, parallel=min(a.parallel, 8))
        else:
            rows = run(items, out, views, parallel=a.parallel, role=a.role)
    else:
        rows = [json.loads(x) for x in (out / "answers.jsonl").read_text().splitlines() if x.strip()]
        info = json.loads((out / "run_info.json").read_text()) if (out / "run_info.json").exists() else {}
        if info.get("n_scenes"):

            last = {}
            for x in rows:
                last[x["id"]] = x["img_sig"]
            rows = [x for x in rows if x["img_sig"] == last[x["id"]]]
    s = summarize(rows)
    if (out / "requests.jsonl").exists():
        s["jev_requests"] = jev_request_stats(out)
    (out / "summary.json").write_text(json.dumps(s, indent=1))
    before = json.loads((Path(a.compare) / "summary.json").read_text()) if a.compare else None
    write_tables(s, out, before)
    o = s["overall"]
    print(f"overall {o['acc']:.3f} CI {o['ci95_scenes']} n_q={o['n_questions']} consistency {o['order_consistency']}")
    for room, v in s["per_room"].items():
        low = [f"{d['attr']}={d['acc']:.2f}" for d in s["per_room_attr"].values() if d["room"] == room]
        print(f"  {room:13s} {v['acc']:.3f} | " + " ".join(low))


if __name__ == "__main__":
    main()
