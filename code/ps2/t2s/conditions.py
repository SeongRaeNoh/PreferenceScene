from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any, Mapping

from ..methods.llm_common import format_persona, room_label


def _article(word: str) -> str:
    return "an" if word[:1].lower() in "aeiou" else "a"


def base_text(public: Mapping[str, Any]) -> str:
    room = room_label(public['room_type'])
    return (f"{_article(room)} {room} designed for the person described here.\n"
            f"The person's request: \"{public['query'].strip()}\"\n"
            f"About the person:\n{format_persona(public['persona'])}")


def history_text(rounds: list[Mapping[str, Any]]) -> str:
    if not rounds:
        return ""
    blocks = [f"Round {r['round']}\nDesign shown: {r['scene_text']}\nCritique: \"{r['critique'].strip()}\"\n"
              f"Score: {int(r['score'])} out of 10" for r in rounds]
    return ("The person saw earlier designs of this room. For each round: the design shown, the person's critique "
            "and a satisfaction score from 1 (not satisfied) to 10 (fully satisfied).\n" + "\n\n".join(blocks)
            + "\nDesign the room again so that it matches the person better, taking all of this feedback into account.")


def plan_text(plan: Mapping[str, str], schema: Mapping[str, Any]) -> str:
    lines = [f"  - {a.replace('_', ' ')}: {plan[a]}" for a in schema["attributes"] if a in plan]
    return "Design attributes inferred for this person:\n" + "\n".join(lines)


def condition_text(public: Mapping[str, Any], condition: str, *, rounds: list | None = None,
                   plan: Mapping[str, str] | None = None, schema: Mapping[str, Any] | None = None) -> str:
    t = base_text(public)
    if condition == "query":
        return t
    if condition == "history":
        h = history_text(rounds or [])
        return f"{t}\n{h}" if h else t
    if condition == "plan":
        if plan is None or schema is None:
            raise ValueError("condition 'plan' needs plan and schema")
        return f"{t}\n{plan_text(plan, schema)}"
    raise ValueError(f"unknown condition {condition!r}")


def shell(room_type: str) -> dict[str, Any]:
    from .. import bench
    from ..realize.realize import realize
    v = bench.bench_version()
    if v == "v2":
        room = realize(room_type, {}, seed=0)["room"]
    else:
        from ..runner.reference import room_modes
        room = realize(room_type, room_modes(room_type, v), seed=0, schema_version=bench.base_version(v))["room"]
    return {"shell_id": f"ps2_{room_type}", **{k: room[k] for k in ("polygon", "height", "doors", "windows")}}


def holodeck_job(public: Mapping[str, Any], text: str, seed: int, job_id: str) -> dict[str, Any]:
    return {"job_id": job_id, "room_type": public["room_type"], "seed": int(seed), "shell": shell(public["room_type"]),
            "caption": text}


def holodeck_scene_text(house: Mapping[str, Any], max_objects: int = 40) -> str:
    r = house.get("r2u") or {}
    mats = r.get("materials") or {}
    names = Counter()
    for key in ("floor_objects", "wall_objects", "small_objects"):
        for o in house.get(key) or []:
            n = str(o.get("object_name") or o["id"].split("|")[0]).split(" (")[0]
            names[re.sub(r"-\d+$", "", n).replace("_", " ").strip()] += 1
    objs = ", ".join(f"{n} ({c})" if c > 1 else n for n, c in names.most_common(max_objects))
    return (f"floor: {(mats.get('floor') or {}).get('design', '?')}; walls: {(mats.get('wall') or {}).get('design', '?')}; "
            f"objects: {objs or 'none'}")


def object_counts_text(ids, max_objects: int = 40) -> str:
    names = Counter(re.sub(r"[-_]\d+$", "", str(i)).replace("_", " ").replace("-", " ").strip() for i in ids)
    return ", ".join(f"{n} ({c})" if c > 1 else n for n, c in names.most_common(max_objects)) or "none"


def finalize_scene(scene: dict[str, Any], room_type: str, system: str) -> dict[str, Any]:
    from ..realize import core
    if room_type not in core.RENDER_ROOM_TYPE:
        from ..realize.realize import load_room3
        load_room3(room_type)
    out = json.loads(json.dumps(scene))
    out["room"]["room_type"] = core.RENDER_ROOM_TYPE[room_type]
    out.setdefault("r2u_meta", {})["ps2"] = {"system": system, "bench_room_type": room_type}
    return out
