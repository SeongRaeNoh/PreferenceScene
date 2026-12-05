from __future__ import annotations

import hashlib
import json
import math
import os
import random
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any

RULE = os.environ.get("PS2_T2S_FAIL_RULE", "on")
INFRA_RUNS = int(os.environ.get("PS2_T2S_INFRA_RUNS", "3"))
INFRA_PAUSE_S = float(os.environ.get("PS2_T2S_INFRA_PAUSE_S", "60"))
VERSION = "fr2-v1"


def active() -> bool:
    return RULE != "old"


RULES: list[tuple[str, str, str]] = [


    ("infra", "nested_infra_exhausted", r"attempts failed \(infrastructure\)"),

    ("surfaces", "holodeck_surfaces_failed", r"holodeck g[0-9a-f]{20}: all \d+ attempts failed|surfaces: holodeck generation failed"),
    ("infra", "llm_connection", r"APIConnectionError|Connection error|RemoteDisconnected|Connection reset|Connection aborted|"
                                r"ConnectTimeout|ReadTimeout|APITimeoutError|Bad Gateway|Service Unavailable|Connection refused"),
    ("infra", "environment", r"ModuleNotFoundError|No such file or directory: '/data|No such file or directory: '/home|command not found"),
    ("infra", "memory_cap_kill", r"rc=-9\b|Memory cgroup out of memory|guard kill"),
    ("infra", "tasks_cap", r"ThreadPoolBuildError|WouldBlock|Resource temporarily unavailable|can't start new thread"),
    ("infra", "transport", r"scp failed|mkdir failed|file missing|ssh: connect|Connection timed out during banner"),
    ("limit", "idesign_backtrack_300s", r"backtrack exceeded"),

    ("limit", "idesign_edge_extraction_60s", r"PS2EdgeExtractionLimit"),
    ("limit", "idesign_correction_loop_bound", r"correction loop"),
    ("limit", "idesign_child_time_limit", r"rc=timeout"),
    ("limit", "wrapper_time_limit", r"gen_rc=124\b|TimeoutExpired"),
    ("crash", "sigkill_137_unattributed", r"gen_rc=137\b"),
    ("crash", "segfault_139", r"gen_rc=139\b|Segmentation fault|Fatal Python error"),

    ("method", "layoutvlm_sandbox_program", r"Error in the sandbox code"),
    ("method", "layoutvlm_released_filter_onCeiling", r"has no attribute 'onCeiling'"),
    ("method", "idesign_E2_room_prior", r"'NoneType' object has no attribute 'keys'"),
    ("method", "idesign_block_count", r"number of blocks from the designer"),
    ("method", "idesign_object_not_found", r"Object not found in scene graph"),
    ("method", "holodeck_object_selection_empty", r"not enough values to unpack \(expected 2, got 0\)"),
    ("method", "holodeck_argmax_empty", r"argmax of an empty sequence"),
    ("method", "holodeck_floor_plan_parse", r"floor plan reply could not be parsed"),
    ("method", "reply_literal_eval", r"literal_eval"),
    ("method", "r3l_dsl_parse_after_own_retries", r"Failed to parse DSL after retries"),
    ("method", "r3l_plan_extract", r"Failed to extract plan"),
    ("method", "r3l_plan_validation", r"variance_type must be|validate_object_plan"),
    ("method", "ovb1_select_parse", r"\(select\)|no dictionary in the reply"),
    ("method", "layoutgpt_no_usable_box", r"no usable box"),
    ("method", "python_exception", r"(?:Value|Index|Key|Type|Attribute|Assertion|Runtime|Syntax|ZeroDivision)Error"),
]
RERUN_KINDS = {"infra"}


FIXED_SURFACES = {"wall": {"material": "acg:PaintedPlaster017"}, "floor": {"material": "acg:WoodFloor051"}}


RANDOM_TRIES = 10
RANDOM_SHRINK_M = 0.05


def classify(text: str | None) -> tuple[str, str]:
    t = text or ""
    first = idesign_first_child(t)
    if first is not None:
        t = first
    for kind, cls, rx in RULES:
        if re.search(rx, t, re.S):
            return kind, cls
    return "unclassified", "unclassified"


def idesign_first_child(text: str) -> str | None:
    m = re.search(r'"attempt_errors": \[(.*)\]\}', (text or "").replace('\\"', '"'), re.S)
    if not m:
        return None
    body = m.group(1).strip().strip('"')
    parts = [x for x in body.split('", "') if x]
    return parts[0] if parts else None


def failure_record(system: str, gen_id: str, job: dict, runs: list[dict], kind: str, cls: str) -> dict[str, Any]:
    return {"format": "ps2-gen-failed/1", "rule": VERSION, "gen_id": gen_id, "system": system, "seed": job.get("seed"),
            "kind": kind, "class": cls, "runs": runs, "rerun": kind in RERUN_KINDS}


def seed_of(key: str) -> int:
    return int(hashlib.sha256(f"fr2-random/{key}".encode()).hexdigest()[:16], 16)


@lru_cache(maxsize=1)
def _assets() -> dict[str, dict]:
    from ..realize import core
    return {a["uid"]: a for a in core.catalog()["assets"]}


def asset_info(uid: str) -> dict | None:
    a = _assets().get(uid)
    if a is None or a.get("size_w_m") is None:
        return None
    return {"type": a["type"], "placement": a.get("placement"),
            "size": [float(a["size_w_m"]), float(a["size_d_m"]), float(a["size_h_m"])]}


def _read(p: Path) -> Any:
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def chosen_assets(system: str, d: Path) -> tuple[list[str], str] | None:
    d = Path(d)
    uids: list[str] = []
    if system == "layoutvlm":
        src, j = "objects.json", _read(d / "objects.json")
        uids = [str(u) for u in ((j or {}).get("instances") or [])]
    elif system == "r3l":
        src, j = "selection.json", _read(d / "selection.json")
        uids = [str(x[1]) for x in ((j or {}).get("floor_objects") or []) if isinstance(x, (list, tuple)) and len(x) > 1]
    elif system == "idesign":
        src, j = "retrieval.json", _read(d / "retrieval.json")
        uids = [str(v["uid"]) for v in ((j or {}).get("objects") or {}).values() if isinstance(v, dict) and v.get("uid")]
    else:
        return None
    return (uids, src) if uids else None


def _inside(poly: list, x: float, y: float) -> bool:
    c = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i][:2], poly[(i + 1) % len(poly)][:2]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1:
            c = not c
    return c


def _corners(x: float, y: float, yaw: float, w: float, d: float) -> list[tuple[float, float]]:
    c, s = math.cos(yaw), math.sin(yaw)
    return [(x + c * dx - s * dy, y + s * dx + c * dy) for dx, dy in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]


def random_place(uids: list[str], shell: dict, seed_key: str) -> tuple[list[dict], list[str]]:
    rng = random.Random(seed_of(seed_key))
    poly = [tuple(map(float, p[:2])) for p in shell["polygon"]]
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    out: list[dict] = []
    unknown: list[str] = []
    n_type: Counter = Counter()
    for u in uids:
        a = asset_info(u)
        if a is None:
            unknown.append(u)
            continue
        w, dd, h = a["size"]
        for t in range(1, RANDOM_TRIES + 1):
            for _ in range(100000):
                x, y = rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))
                if _inside(poly, x, y):
                    break
            else:
                raise ValueError(f"no point inside the polygon {poly}")
            deg = rng.randrange(360)
            yaw = math.remainder(math.radians(deg), 2 * math.pi)
            if all(_inside(poly, cx, cy) for cx, cy in _corners(x, y, yaw, max(0.0, w - RANDOM_SHRINK_M), max(0.0, dd - RANDOM_SHRINK_M))):
                break
        k = n_type[a["type"]]
        n_type[a["type"]] += 1
        out.append({"id": f"{a['type']}-{k}", "asset": u, "x": round(x, 5), "y": round(y, 5), "z": 0.0, "yaw": round(yaw, 6),
                    "size": [round(v, 5) for v in a["size"]], "placement": "free", "type": a["type"], "hsv_tint": None,
                    "fr_random": {"tries": t, "deg": deg, "catalog_placement": a["placement"]}})
    return out, unknown


def empty_scene(room_type: str, shell: dict, wall: dict | None, floor: dict | None, lighting: dict | None = None,
                why: str = "") -> dict[str, Any]:
    room = {"room_type": room_type, "shell_id": f"ps2_{room_type}", "rug": None, "wall": wall, "floor": floor,
            **{k: shell[k] for k in ("polygon", "height", "doors", "windows")}}
    return {"format": "r2u-scene/0", "quality": "final", "lighting": lighting or {"time_of_day": "day"}, "room": room,
            "objects": [], "r2u_meta": {"fr_fallback": {"kind": "empty_room", "why": why[:300], "rule": VERSION}}}


def fallback_scene(system: str, gen_dir: Path, gen_id: str, room_type: str, shell: dict, wall: dict | None,
                   floor: dict | None, lighting: dict | None, why: str) -> dict[str, Any]:
    sc = empty_scene(room_type, shell, wall, floor, lighting, why)
    ch = chosen_assets(system, gen_dir)
    if ch:
        objs, unknown = random_place(ch[0], shell, gen_id)
        if objs:
            sc["objects"] = objs
            sc["r2u_meta"]["fr_fallback"].update(
                kind="random_placement", source=ch[1], n_chosen=len(ch[0]), n_placed=len(objs), unknown_uids=unknown,
                seed_key=gen_id, procedure="LayoutVLM fill_result_with_random_placements (utils/placement_utils.py, 85d06b4)")
    return sc
