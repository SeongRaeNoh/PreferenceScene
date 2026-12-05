#!/usr/bin/env python
import os
import sys


LLM_URL = os.environ.get("PS2_LLM_URL", "")
os.environ["PS2_LLM_URL"] = "http://127.0.0.1:9"
os.environ["PS2_USER_URL"] = "http://127.0.0.1:9"
os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
sys.dont_write_bytecode = True

import argparse
import collections
import copy
import dataclasses
import hashlib
import json
import math
import shutil
import socket
import tempfile
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TREE = "code"
ROOT = Path(os.environ.get("PS2_ROOT", Path(__file__).resolve().parents[3]))
JF = ROOT / "configs"
MODE = os.environ.get("FP4_MODE", "")
SWITCHES = ("FURNISH", "FILL", "V3B", "V3C", "V3D")
DENS_ENV = ("PS2_DENS1_FURNISH", "PS2_DENS1_FILL", "PS2_DENS1_ANSWERS", "PS2_DENS1_V3B", "PS2_DENS1_V3C", "PS2_DENS1_V3D")
EXC = ("wall_panel", "lamp_bulb", "floor_skin", "led_strip", "curtain")
PREFIX = os.environ.get("FP4_PREFIX") or "fp4n_"
GEMMA_CACHE = ROOT / "runs" / os.environ.get("FP4_CACHE", "fp4_cache") / "gemma"
GEMMA_MAX_TOKENS = 4000
METHOD_DIR = "llm_refine_open"
CHUNK = int(os.environ.get("FP_CHUNK", "4"))
HEALTH_WAIT_S, HEALTH_TRIES = 60, 30


HEALTH_TIMEOUT_S = 30.0
REF_LIST = ROOT / "runs" / "code_tree_md5_ref.txt"
BOX_F, BOX_F_MD5 = JF / "box_f.py", "1b28f7d09257745ba961bf1803b7e71a"
MARKER_FILES = ("variant.txt", "test_config.json", "instances_md5.txt")

RUNS = {"mref_test_v4": "all", "mref_test_v4b": "all", "mref_test_v4_r1": "all", "mref_test_v4b_r1": "all"}


class Fatal(RuntimeError):
    pass


def die(code: int, msg: str) -> None:
    print(("REFUSED: " if code == 3 else "ERROR: ") + msg, file=sys.stderr, flush=True)
    sys.exit(code)


def log(msg: str) -> None:
    print(time.strftime("%H:%M:%S ") + msg, flush=True)


def dumps_record(obj) -> str:
    return json.dumps(obj, indent=1, ensure_ascii=False)


def split(scene: dict) -> dict:
    c = {"counted": 0, "floor": 0, "support": 0, "wall": 0, "other": 0}
    for o in scene["objects"]:
        t = o.get("type")
        if t in EXC:
            continue
        c["counted"] += 1
        if o.get("on") or o.get("placement") == "on_top":
            c["support"] += 1
        elif o.get("placement") == "wall_mounted" and o.get("layer") is None:
            c["wall"] += 1
        elif o.get("layer") is None and o.get("placement") != "ceiling" and t not in ("ceiling_lamp", "rug"):
            c["floor"] += 1
        else:
            c["other"] += 1
    return c


def pose_key(o: dict) -> tuple:
    return (o.get("asset"), o.get("type"), o["x"], o["y"], o["z"], o["yaw"])


def moved2(ctl: dict, dense: dict) -> list:
    def rl(sc):
        return [o for o in sc["objects"] if o.get("layer") is None and o.get("type") not in EXC]
    D = rl(dense)
    free = [True] * len(D)
    attr = {o["id"]: o.get("attr") for o in ctl["meta"]["open"]["objects"]}
    rest = []
    for o in rl(ctl):
        k = pose_key(o)
        j = next((i for i, d in enumerate(D) if free[i] and pose_key(d) == k), None)
        if j is None:
            rest.append(o)
        else:
            free[j] = False
    out = []
    for o in rest:
        best = None
        for i, d in enumerate(D):
            if free[i] and d.get("asset") == o.get("asset") and d.get("type") == o.get("type"):
                dist = math.dist((o["x"], o["y"], o["z"]), (d["x"], d["y"], d["z"]))
                if best is None or dist < best[0]:
                    best = (dist, i)
        if best is not None:
            free[best[1]] = False
        out.append({"id": o["id"], "type": o.get("type"), "owner": attr.get(o["id"]),
                    "dist_m": None if best is None else round(best[0], 3)})
    return out


def stages_of(rec: dict, which: str) -> list:
    out = []
    if which == "all":
        for k, r in enumerate(rec.get("rounds") or []):
            if r.get("round") != k + 1:
                raise RuntimeError(f"rounds[{k}].round is {r.get('round')}")
            out.append((f"round_{k + 1}", ("rounds", k)))
    out.append(("final", ("final",)))
    return out


def node(rec: dict, loc: tuple) -> dict:
    return rec["final"] if loc[0] == "final" else rec["rounds"][loc[1]]


def read_lines(out: Path) -> dict:
    lines = {}
    for p in sorted(out.glob("fp_rebuild.*.jsonl")):
        for ln in p.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                d = json.loads(ln)
                lines[(d["file"], d["stage"])] = d
    return lines


def record_files(run: str) -> list:
    d = ROOT / "runs" / run / "episodes" / METHOD_DIR
    return sorted(f for f in os.listdir(d) if f.endswith(".json") and not f.endswith(".failed.json"))


def tree_check(run: str) -> list:
    def rd(p):
        return {ln.split(None, 1)[1].strip(): ln.split(None, 1)[0] for ln in p.read_text().splitlines() if ln.strip()}
    if not (REF_LIST.is_file() and (ROOT / "runs" / run / "code_tree_md5.txt").is_file()):
        return []
    ref, own = rd(REF_LIST), rd(ROOT / "runs" / run / "code_tree_md5.txt")
    diff = sorted(p for p in set(ref) | set(own) if ref.get(p) != own.get(p))
    bad = [p for p in diff if not p.startswith("ps2/methods/")]
    if bad:
        die(3, f"run {run}: its code tree differs from the reference tree outside ps2/methods/: {bad}")
    return diff


def copy_markers(run: str, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for f in MARKER_FILES:
        s, d = ROOT / "runs" / run / f, out / f
        if s.is_file() and not d.exists():
            shutil.copy2(s, d)


def finalize(run: str, out: Path, which: str) -> int:
    lines = read_lines(out)
    files = record_files(run)
    planned, missing, errors, ident_false, built, no_record = 0, [], [], [], 0, []
    for f in files:
        rec = json.loads((ROOT / "runs" / run / "episodes" / METHOD_DIR / f).read_text(encoding="utf-8"))
        for stage, _loc in stages_of(rec, which):
            planned += 1
            d = lines.get((f, stage))
            if d is None:
                missing.append([f, stage])
            elif d.get("error"):
                errors.append([f, stage, str(d["error"])[:200]])
            elif not d.get("identity"):
                ident_false.append([f, stage, d.get("hash_before"), d.get("hash_off")])
            else:
                built += 1
        if not ((out / "episodes" / METHOD_DIR / f) if which == "final" else (out / "full_records" / f)).is_file():
            no_record.append(f)
    copy_markers(run, out)
    marker = None
    if not no_record and out.name == f"{PREFIX}{run}":
        marker = JF / (f"{out.name}.done" if which == RUNS[run] else f"{out.name}.final.done")
        marker.write_text(f"0 {time.strftime('%F %T')}\n")
    (out / "identity_false.txt").write_text("".join(" ".join(map(str, x)) + "\n" for x in ident_false))
    S = {"run": run, "out": str(out), "episodes": len(files), "records": len(files) - len(no_record),
         "scenes_planned": planned, "scenes_built": built, "identity_false": len(ident_false), "errors": len(errors),
         "without_line": len(missing), "done_marker": None if marker is None else str(marker),
         "identity_false_list": ident_false, "error_list": errors[:50], "without_line_list": missing[:50],
         "episodes_without_record": no_record[:50], "time": time.strftime("%F %T")}
    (out / "fp_finalize.json").write_text(json.dumps(S, indent=1) + "\n")
    print("FINALIZE " + json.dumps({k: S[k] for k in ("run", "episodes", "records", "scenes_planned", "scenes_built",
                                                    "identity_false", "errors", "without_line", "done_marker")}), flush=True)
    return 0 if not missing and not errors else 1


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run")
    ap.add_argument("--worker", type=int, default=0)
    ap.add_argument("--of", type=int, default=1)
    ap.add_argument("--out-name")
    ap.add_argument("--only")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--finalize", action="store_true")
    ap.add_argument("--stages", choices=("final", "all"), default="all")
    args = ap.parse_args()

    code = Path.cwd().resolve()
    if code != (ROOT / TREE).resolve():
        die(3, f"cwd {code} is not {ROOT / TREE}")
    sys.path.insert(0, str(code))
    import ps2
    if Path(ps2.__file__).resolve().parent != code / "ps2":
        die(3, f"ps2 was imported from {ps2.__file__}, not from {code}")

    run = args.run
    if run not in RUNS:
        die(2, f"--run must be one of {sorted(RUNS)}")
    out = ROOT / "runs" / (args.out_name or f"{PREFIX}{run}")
    if not out.name.startswith(PREFIX) or out.parent != ROOT / "runs":
        die(2, f"--out-name must start with {PREFIX}")
    if args.finalize:
        sys.exit(finalize(run, out, "final" if (args.stages == "final" or RUNS[run] == "final") else "all"))
    if MODE != "v3d0":
        die(2, "FP4_MODE must be v3d0")
    final_only = args.stages == "final" or RUNS[run] == "final"
    if not (0 <= args.worker < args.of):
        die(2, "--worker I --of N needs 0 <= I < N")


    if os.environ.get("PS2_RENDER_SELECT"):
        die(3, "PS2_RENDER_SELECT is set; the method's runs unset it")
    if os.environ.get("PS2_CAM_UNIFIED") != "1":
        die(3, "PS2_CAM_UNIFIED is not 1; set the variables of configs/flags_method.env (README.md, Furnishing step)")
    flags = {k: v for k, v in sorted(os.environ.items()) if k.startswith(("PS2_INF_", "PS2_DRW_"))}
    if len(flags) != 12:
        die(3, f"{len(flags)} PS2_INF_*/PS2_DRW_* variables are set, not the 12 of configs/flags_method.env")
    if any(os.environ.get(k) for k in DENS_ENV):
        die(3, f"one of {DENS_ENV} is set by the caller; this script sets them per build")
    fl = [ln.split("=", 1) for ln in (JF / "flags_final_pass_v3d0.env").read_text().splitlines() if ln.startswith("PS2_DENS1_")]
    if sorted(k[len("PS2_DENS1_"):] for k, v in fl if v.strip() == "1") != sorted(SWITCHES):
        die(3, f"the PS2_DENS1_*=1 lines of {JF / 'flags_final_pass_v3d0.env'} are not the switches {SWITCHES}")
    tdiff = tree_check(run)

    import importlib.util as _ilu
    _sp = _ilu.spec_from_file_location("fp_box_f", str(BOX_F))
    boxf = _ilu.module_from_spec(_sp)
    _sp.loader.exec_module(boxf)

    from ps2 import bench, llm
    from ps2 import jev as _jev
    from ps2.methods.base import validate_plan
    from ps2.realize.open import _encoder, dens1 as D1
    from ps2.runner.common import scene_hash, write_json_atomic
    from ps2.runner.episode import _unified, make_realize

    jev_calls = []

    def _blocked(self, method, path, body, tag):
        jev_calls.append([method, path, tag])
        raise RuntimeError("Jev request blocked (the furnishing step sends no Jev request)")
    _jev.JevClient._request = _blocked

    url = os.environ.get("FP_GEMMA_URL") or LLM_URL
    if not url:
        die(3, "no Gemma URL: set PS2_LLM_URL (configs/env.sh) or FP_GEMMA_URL")
    ep = dataclasses.replace(llm.ENDPOINTS["llm"], url=url)
    md5 = {k: hashlib.md5((code / "ps2" / "realize" / "open" / f"{k}.py").read_bytes()).hexdigest()
           for k in ("dens1", "place", "build")}

    def wait_health() -> None:
        for k in range(HEALTH_TRIES + 1):
            if llm.health(ep, timeout=HEALTH_TIMEOUT_S):
                return
            if k < HEALTH_TRIES:
                log(f"gemma endpoint {url} does not answer /health; wait {HEALTH_WAIT_S} s ({k + 1}/{HEALTH_TRIES})")
                time.sleep(HEALTH_WAIT_S)
        raise Fatal(f"gemma endpoint {url}: no /health answer after {HEALTH_TRIES} waits of {HEALTH_WAIT_S} s")

    def gemma(room, pkey, prompt, schema):
        cf = GEMMA_CACHE / f"{room}__{pkey}__{hashlib.sha256(prompt.encode('utf-8')).hexdigest()[:8]}.json"

        def stored(cache, seconds, raced=False):
            rec = json.loads(cf.read_text(encoding="utf-8"))
            if rec.get("prompt") != prompt:
                raise RuntimeError(f"Gemma cache {cf} holds another prompt")
            return dict(rec, cache=cache, file=str(cf), seconds=seconds, raced=raced)
        if cf.exists():
            return stored("hit", 0.0)
        seed = int(pkey[:8], 16) % (2 ** 31)
        msgs = [{"role": "user", "content": prompt}]
        last = None
        for _try in range(4):
            t0, err = time.time(), None
            try:
                try:
                    r = llm.chat(ep, msgs, schema=schema, schema_name="dressing", max_tokens=GEMMA_MAX_TOKENS,
                                 seed=seed, timeout=300.0, retries=1, temperature=0.0)
                    reply, mode = r.parsed, "schema"
                except llm.LLMError as e:
                    err = str(e)[:300]
                    raise RuntimeError(f"schema call failed: {err}")
                    reply, mode = json.loads(r.content[r.content.find("{"): r.content.rfind("}") + 1]), "free"
                break
            except Fatal:
                raise
            except Exception as e:
                last = f"{type(e).__name__}: {str(e)[:200]}"
                log(f"the Gemma call of {cf.name} failed ({last}); try {_try + 1} of 4")
                if _try < 3:
                    time.sleep(15)
                    wait_health()
        else:
            raise RuntimeError(f"the Gemma call failed twice: {last}")
        secs = round(time.time() - t0, 1)
        rec = {"room": room, "plan_key": pkey, "model": r.model, "url": ep.url, "seed": seed, "temperature": 0.0,
               "mode": mode, "schema_error": err, "finish": r.finish_reason, "prompt_tokens": int(r.prompt_tokens),
               "completion_tokens": int(r.completion_tokens), "call_seconds": secs,
               "written": time.strftime("%Y-%m-%d %H:%M:%S %z"), "prompt": prompt, "raw": r.content, "reply": reply}
        cf.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix="." + cf.name + ".", dir=str(cf.parent))
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(rec, f, indent=1, ensure_ascii=False)
        raced = False
        try:
            os.link(tmp, cf)
        except FileExistsError:
            raced = True
        finally:
            os.unlink(tmp)
        return stored("miss", secs, raced)

    def build(room, plan, bench_v, rseed, switches=(), answers=None):
        for k in DENS_ENV:
            os.environ.pop(k, None)
        for s in switches:
            os.environ[f"PS2_DENS1_{s}"] = "1"
        if switches:
            os.environ["PS2_DENS1_ANSWERS"] = str(answers)
        t0 = time.time()
        try:
            scene = _unified(make_realize(bench_v)(room, copy.deepcopy(plan), rseed))
        finally:
            for k in DENS_ENV:
                os.environ.pop(k, None)
        if jev_calls:
            raise Fatal(f"a build asked Jev: {jev_calls[:3]}")
        return scene, scene_hash(scene), round(time.time() - t0, 2)

    src = ROOT / "runs" / run / "episodes" / METHOD_DIR
    if not src.is_dir():
        die(2, f"{src} does not exist: run scripts/run_interaction.py for this bench first")
    files = record_files(run)
    if args.only:
        only = [ln.strip() for ln in Path(args.only).read_text().splitlines() if ln.strip() and not ln.startswith("#")]
        if any(f not in files for f in only):
            die(2, f"--only names a file that {src} does not hold")
        mine = only
    else:
        mine = [f for j, f in enumerate(files) if j % args.of == args.worker]
    if args.limit:
        mine = mine[:args.limit]
    wait_health()
    out.mkdir(parents=True, exist_ok=True)
    (out / "answers").mkdir(exist_ok=True)
    copy_markers(run, out)
    jl = out / f"fp_rebuild.{args.worker}.jsonl"
    lines = read_lines(out)
    log(f"furnishing step, worker {args.worker} of {args.of}: run {run} stages {RUNS[run]} episodes {len(mine)} of {len(files)}; out {out}; "
        f"lines found {len(lines)}; tree {TREE} dens1 {md5['dens1'][:8]} place {md5['place'][:8]} list "
        f"{os.environ.get('BUILD_TREE_LIST_MD5')}; gemma {url} model {ep.model}; files of the run's tree that differ "
        f"from the reference tree: {tdiff}; encoder threads {os.environ.get('PS2_OPEN_ENCODER_THREADS')}")

    def put(line: dict) -> None:
        lines[(line["file"], line["stage"])] = line
        with jl.open("a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")

    def good(key) -> bool:
        return key in lines and not lines[key].get("error")

    def base_of(job: dict) -> dict:
        rec = job["rec"]
        return {"run": run, "file": job["fname"], "stage": job["stage"], "instance": rec["instance_id"],
                "seed": rec["seed"], "room": rec["room_type"], "bench_version": rec["bench_version"],
                "worker": [args.worker, args.of], "record": str(src / job["fname"]),
                "hash_before": node(rec, job["loc"])["scene_hash"], "time": time.strftime("%F %T")}

    pool = ThreadPoolExecutor(CHUNK)
    inflight = {}

    def phase1(job: dict):
        rec, nd = job["rec"], node(job["rec"], job["loc"])
        room, bv, rseed = rec["room_type"], rec["bench_version"], int(rec.get("realize_seed", 0))
        plan, h_ep = nd["plan"], nd["scene_hash"]
        validate_plan(plan, bench.load_schema(room, version=bv))
        ctl, h_off, s_off = build(room, plan, bv, rseed)
        if h_off != h_ep:
            put(dict(base_of(job), hash_off=h_off, identity=False, seconds={"control": s_off}))
            log(f"{job['fname']} {job['stage']}: IDENTITY FALSE (recorded {h_ep[:12]}, control {h_off[:12]}); not dressed")
            return None
        specs = D1.specs_of(room, plan)
        pkey = D1.plan_key(specs)
        drawn = set(D1.shell_types(room, plan, rseed)) | {str(o.get("type")) for o in ctl["meta"]["open"]["objects"]
                                                          if o.get("attr") is None}
        stem = f"{job['fname'][:-5]}__{job['stage']}"
        sv_path = out / "answers" / f"{stem}__survey.json"
        write_json_atomic(sv_path, D1.survey_answers(room, specs, mode="full"))
        sv, _h, s_sv = build(room, plan, bv, rseed, ("FILL",), sv_path)
        if moved2(ctl, sv) or len(sv["objects"]) != len(ctl["objects"]):
            raise RuntimeError("the survey build differs from the control build")
        survey = sv["meta"]["open"]["dens1"]["fill"]["survey"]
        lists = D1.dress_lists_v3(D1.dress_lists(room, specs, drawn, mode="full"))
        present = D1.present_pieces(ctl)
        poly = ctl["room"]["polygon"]
        present["room_m"] = [round(max(p[k] for p in poly) - min(p[k] for p in poly), 2) for k in (0, 1)]
        prompt = D1.dress_prompt_v3d(room, specs, present, survey, lists)
        ckey = f"{room}__{pkey}__{hashlib.sha256(prompt.encode('utf-8')).hexdigest()[:8]}"
        dup = ckey in inflight
        if not dup:
            inflight[ckey] = pool.submit(gemma, room, pkey, prompt, D1.v3d_reply_schema(specs, lists, survey))
        return {"ctl": ctl, "h_off": h_off, "s_off": s_off, "s_sv": s_sv, "specs": specs, "pkey": pkey, "drawn": drawn,
                "survey": survey, "lists": lists, "present": present, "fut": inflight[ckey], "dup": dup, "stem": stem,
                "room": room, "bv": bv, "rseed": rseed, "plan": plan, "h_ep": h_ep}

    def phase2(job: dict, st: dict) -> dict:
        try:
            g = copy.deepcopy(st["fut"].result())
        except Fatal:
            raise
        except RuntimeError as e:
            if "the Gemma call failed" not in str(e):
                raise
            return fallback(job, st, str(e))
        if st["dup"]:
            g["cache"], g["seconds"] = "dup", 0.0
        ctl, room, specs, survey, lists = st["ctl"], st["room"], st["specs"], st["survey"], st["lists"]
        rep7, v3d_drop, v3d_log = D1.v3d_avoid(g["reply"], specs, lists, survey)
        rep_, v3_drop, v3_log = D1.v3_tops(rep7, survey, D1.v3_seats(ctl, survey))
        ans, dropped = D1.dress_answers(room, specs, rep_, lists, survey, st["drawn"], mode="full")
        ans, dropped = D1.v3_check(ans, v3d_drop + v3_drop + list(dropped), survey, st["present"], v3_log)
        ans["v3d"] = v3d_log
        apath = out / "answers" / f"{st['stem']}.json"
        write_json_atomic(apath, ans)
        sc, h, s_dense = build(room, st["plan"], st["bv"], st["rseed"], SWITCHES, apath)
        s2 = copy.deepcopy(sc)
        s2.setdefault("meta", {})["scene_id"] = f"{sc['meta'].get('room_type', 'scene')}_{h[:16]}"
        s2["quality"] = "final"
        sp = out / "scenes" / h[:2] / h / "scene.json"
        if not sp.exists():
            write_json_atomic(sp, s2)
        if scene_hash(json.loads(sp.read_text(encoding="utf-8"))) != h:
            raise RuntimeError(f"the scene file {sp} does not have scene hash {h}")
        tr = sc["meta"]["open"].get("dens1") or {}
        tf, tl = tr.get("furnish") or {}, tr.get("fill") or {}
        wl = tl.get("walls") or {}
        attr_of = {o["id"]: o.get("attr") for o in sc["meta"]["open"]["objects"]}
        tkey = lambda k: k.split(".", 1)[1].rstrip("0123456789")
        added = [("room", t, attr_of.get(oid)) for _k, t, oid in tf.get("placed", [])]
        added += [("top", tkey(k), (row.get("owners") or {}).get(k, tl.get("owner")))
                  for row in tl.get("tops", []) for k in row["placed"]]
        added += [("wall", tkey(k), wl.get("attr")) for k in wl.get("placed", [])]
        not_placed = [["room", k, "no place (wall run, capacity, support or floor spot)"] for k in tf.get("not_placed", [])]
        not_placed += [["top:" + row["top"], *x] for row in tl.get("tops", []) for x in row["not_placed"]]
        not_placed += [["wall", *x] for x in wl.get("not_placed", [])]
        bx = boxf.report(ctl, sc)
        fp = {"hash_before": st["h_ep"], "hash_fp": h, "counted_before": split(ctl), "counted_after": split(sc),
              "n_added": len(added),
              "added": [[p, t, o, n] for (p, t, o), n in sorted(collections.Counter(added).items(), key=lambda x: str(x[0]))],
              "moved": moved2(ctl, sc),
              "box_before": {k: bx["ctl"][k] for k in ("n_obj", "n_hit", "n_pairs")},
              "box_after": {k: bx["dense"][k] for k in ("n_obj", "n_hit", "n_pairs", "n_added", "n_added_hit")},
              "dropped_by_check": dropped, "not_placed": not_placed, "avoid": v3d_log["avoid"], "avoid_dropped": v3d_log["dropped"], "avoid_missing": v3d_log["missing"],
              "gemma": {"seconds": g["seconds"], "prompt_tokens": g.get("prompt_tokens"),
                        "completion_tokens": g.get("completion_tokens"), "cache_hit": g["cache"] != "miss"}}
        return dict(base_of(job), hash_off=st["h_off"], identity=True, hash_fp=h, scene_file=str(sp), plan_key=st["pkey"],
                    prompt_sha8=Path(g["file"]).stem.split("__")[-1], final_pass=fp,
                    value_states=ans["fill"].get("states"), violations_before=ctl["meta"].get("violations"),
                    violations_after=sc["meta"].get("violations"), box_pairs=bx["dense"]["pairs"],
                    box_pairs_equal_geom=[bx["ctl"]["pairs_equal_geom"], bx["dense"]["pairs_equal_geom"]], v3b=tr.get("v3b"), v3c=tr.get("v3c"),
                    fill_error=tl.get("error"),
                    gemma={k: g.get(k) for k in ("cache", "seconds", "prompt_tokens", "completion_tokens", "mode",
                                                 "schema_error", "finish", "file", "model", "raced", "url")},
                    seconds={"control": st["s_off"], "survey": st["s_sv"], "dense": s_dense})

    def fallback(job: dict, st: dict, why: str) -> dict:
        ctl, h = st["ctl"], st["h_ep"]
        s2 = copy.deepcopy(ctl)
        s2.setdefault("meta", {})["scene_id"] = f"{ctl['meta'].get('room_type', 'scene')}_{h[:16]}"
        s2["quality"] = "final"
        sp = out / "scenes" / h[:2] / h / "scene.json"
        if not sp.exists():
            write_json_atomic(sp, s2)
        if scene_hash(json.loads(sp.read_text(encoding="utf-8"))) != h:
            raise RuntimeError(f"the fallback scene file {sp} does not have scene hash {h}")
        bx = boxf.report(ctl, ctl)
        fp = {"hash_before": h, "hash_fp": h, "status": "call_failed", "call_error": why[:300],
              "counted_before": split(ctl), "counted_after": split(ctl), "n_added": 0, "added": [], "moved": [],
              "box_before": {k: bx["ctl"][k] for k in ("n_obj", "n_hit", "n_pairs")},
              "box_after": {k: bx["dense"][k] for k in ("n_obj", "n_hit", "n_pairs", "n_added", "n_added_hit")},
              "dropped_by_check": [], "not_placed": [], "avoid": {}, "avoid_dropped": [], "avoid_missing": [],
              "gemma": {"seconds": None, "prompt_tokens": None, "completion_tokens": None, "cache_hit": False}}
        log(f"{job['fname']} {job['stage']}: FALLBACK (final-pass call failed; scene delivered without the final pass)")
        return dict(base_of(job), hash_off=st["h_off"], identity=True, hash_fp=h, scene_file=str(sp), plan_key=st["pkey"],
                    prompt_sha8=None, final_pass=fp, fallback=True, value_states=None,
                    violations_before=ctl["meta"].get("violations"), violations_after=ctl["meta"].get("violations"),
                    box_pairs=bx["dense"]["pairs"], box_pairs_equal_geom=[bx["ctl"]["pairs_equal_geom"], bx["dense"]["pairs_equal_geom"]],
                    v3b=None, v3c=None, fill_error=None, gemma={"cache": "failed", "error": why[:300]},
                    seconds={"control": st["s_off"], "survey": st["s_sv"], "dense": 0.0})

    def write_record(fname: str, raw: str, rec: dict, stages: list) -> None:
        new = copy.deepcopy(rec)
        fp = {"task": "final_pass", "stage_filter": "final" if final_only else RUNS[run], "mode": MODE, "tree": TREE, "dens1_md5": md5["dens1"], "place_md5": md5["place"],
              "build_md5": md5["build"], "tree_list_md5": os.environ.get("BUILD_TREE_LIST_MD5"), "source_run": run,
              "source_record": str(src / fname), "replaced_fields": [],
              "render_note": "the furnishing step rendered nothing: a replaced render.paths entry names the dressed scene's place in "
                             "the render cache; the image exists only after a render task wrote it",
              "stages": {}, "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        for stage, loc in stages:
            ln, nd = lines[(fname, stage)], node(new, loc)
            h0, h1 = nd["scene_hash"], ln["hash_fp"]
            if h0 != ln["hash_before"]:
                raise RuntimeError(f"{fname} {stage}: the line's hash_before is not the record's scene_hash")
            if h1 != h0:
                old = nd["render"]
                if old.get("scene_hash") != h0 or old.get("scene_id") != f"{rec['room_type']}_{h0[:16]}":
                    raise RuntimeError(f"{fname} {stage}: the record's render block does not name the recorded scene")
                paths = {v: p.replace(f"/{h0[:2]}/{h0}/", f"/{h1[:2]}/{h1}/") for v, p in old["paths"].items()}
                if any(h1 not in p for p in paths.values()):
                    raise RuntimeError(f"{fname} {stage}: a render path does not hold the scene hash")
                rep = {"scene_hash": h1, "scene_id": f"{rec['room_type']}_{h1[:16]}", "paths": paths,
                       "source": "final_pass_not_rendered", "wait_s": 0.0, "batch": None}
                nd["scene_hash"] = h1
                nd["render"] = {k: rep.get(k, v) for k, v in old.items()}
                name = "final" if loc[0] == "final" else f"rounds[{loc[1]}]"
                fp["replaced_fields"] += [f"{name}.scene_hash", f"{name}.render"]
            fp["stages"][stage] = ln["final_pass"]
        new["final_pass"] = fp
        chk = copy.deepcopy(new)
        del chk["final_pass"]
        for _stage, loc in stages:
            node(chk, loc)["scene_hash"] = node(rec, loc)["scene_hash"]
            node(chk, loc)["render"] = node(rec, loc)["render"]
        if dumps_record(chk) != raw:
            raise RuntimeError(f"{fname}: the new record differs from the source record outside the replaced fields")
        write_json_atomic(out / "episodes" / METHOD_DIR / fname, new)
        if not final_only:
            (out / "full_records").mkdir(exist_ok=True)
            (out / "full_records" / fname).write_text("")

    eps, pending, state = {}, [], {"rc": 0, "new": 0, "records": 0, "stop": False}

    def err_line(job: dict, e: BaseException) -> None:
        put(dict(base_of(job), error=f"{type(e).__name__}: {str(e)[:400]}"))
        log(f"{job['fname']} {job['stage']}: ERROR {type(e).__name__}: {str(e)[:300]}")
        traceback.print_exc()
        if isinstance(e, Fatal):
            state["rc"], state["stop"] = 4, True

    def try_record(fname: str) -> None:
        if fname not in eps:
            return
        raw, rec, stages = eps[fname]
        if not all((fname, s) in lines and not lines[(fname, s)].get("error") for s, _l in stages):
            if all((fname, s) in lines for s, _l in stages):
                eps.pop(fname)
            return
        if all(lines[(fname, s)].get("hash_fp") for s, _l in stages):
            try:
                write_record(fname, raw, rec, stages)
                state["records"] += 1
            except Exception as e:
                log(f"{fname}: RECORD NOT WRITTEN {type(e).__name__}: {str(e)[:300]}")
                state["rc"] = state["rc"] or 1
        eps.pop(fname)

    def flush() -> None:
        started = []
        for job in pending:
            if state["stop"]:
                break
            if (JF / "STOP").exists():
                log("STOP file found; no further scene is started")
                state["rc"], state["stop"] = 5, True
                break
            try:
                started.append((job, phase1(job)))
            except BaseException as e:
                if isinstance(e, (KeyboardInterrupt, SystemExit)):
                    raise
                err_line(job, e)
        for job, st in started:
            if st is None:
                continue
            try:
                line = phase2(job, st)
                put(line)
                state["new"] += 1
                f_, g_ = line["final_pass"], line["gemma"]
                if line.get("fallback"):
                    continue
                log(f"{job['fname']} {job['stage']}: identity True counted {f_['counted_before']['counted']} -> "
                    f"{f_['counted_after']['counted']}; added {f_['n_added']}, moved {len(f_['moved'])}, box hit "
                    f"{f_['box_before']['n_hit']}/{f_['box_before']['n_obj']} -> {f_['box_after']['n_hit']}/"
                    f"{f_['box_after']['n_obj']}; gemma {g_['cache']} {g_['seconds']} s; builds "
                    f"{line['seconds']['control']}+{line['seconds']['survey']}+{line['seconds']['dense']} s")
            except BaseException as e:
                if isinstance(e, (KeyboardInterrupt, SystemExit)):
                    raise
                err_line(job, e)
        for fname in dict.fromkeys(j["fname"] for j in pending):
            try_record(fname)
        pending.clear()
        inflight.clear()

    t_start = time.time()
    try:
        for n_ep, fname in enumerate(mine):
            if state["stop"]:
                break
            if (JF / "STOP").exists():
                log("STOP file found; ending before the next episode")
                state["rc"], state["stop"] = 5, True
                break
            if (out / "episodes" / METHOD_DIR / fname).is_file() and (final_only or (out / "full_records" / fname).is_file()):
                continue
            raw = (src / fname).read_text(encoding="utf-8")
            rec = json.loads(raw)
            stages = stages_of(rec, "final" if final_only else RUNS[run])
            if rec.get("status") != "complete" or dumps_record(rec) != raw:
                for s, loc in stages:
                    if not good((fname, s)):
                        put(dict(base_of({"fname": fname, "stage": s, "loc": loc, "rec": rec}),
                                 error="source record is not complete or does not serialise to its own bytes"))
                state["rc"] = state["rc"] or 1
                continue
            eps[fname] = (raw, rec, stages)
            todo = [{"fname": fname, "stage": s, "loc": loc, "rec": rec} for s, loc in stages if not good((fname, s))]
            if not todo:
                try_record(fname)
                continue
            pending.extend(todo)
            if len(pending) >= CHUNK:
                flush()
                log(f"progress: episode {n_ep + 1} of {len(mine)}; new scenes {state['new']}; records {state['records']}; "
                    f"{round(time.time() - t_start)} s")
        if pending and not state["stop"]:
            flush()
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
        mem = {}
        try:
            mem["self_hwm_mb"] = next(int(x.split()[1]) // 1024 for x in open("/proc/self/status") if x.startswith("VmHWM"))
            kids = open(f"/proc/self/task/{os.getpid()}/children").read().split()
            mem["children_rss_mb"] = [next(int(x.split()[1]) // 1024 for x in open(f"/proc/{k}/status") if x.startswith("VmRSS"))
                                      for k in kids]
        except Exception:
            pass
        _encoder.close()
    summ = {"run": run, "out": str(out), "worker": [args.worker, args.of], "episodes": len(mine), "new_scenes": state["new"],
            "records_written": state["records"], "exit": state["rc"], "jev_attempts": len(jev_calls), "memory": mem,
            "seconds": round(time.time() - t_start, 1), "host": socket.gethostname(), "gemma_url": url,
            "tree": TREE, "md5": md5, "flags": flags, "written": time.strftime("%Y-%m-%d %H:%M:%S %z")}
    with (out / "invocations.jsonl").open("a") as f:
        f.write(json.dumps(summ, ensure_ascii=False) + "\n")
    print("SUMMARY " + json.dumps({k: summ[k] for k in ("run", "worker", "episodes", "new_scenes", "records_written",
                                                         "exit", "jev_attempts", "memory", "seconds")}), flush=True)
    sys.exit(state["rc"])


if __name__ == "__main__":
    main()
