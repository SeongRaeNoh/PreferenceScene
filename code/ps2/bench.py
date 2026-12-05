from __future__ import annotations

import json
import os
import re
from pathlib import Path

BENCH_ROOT = Path(__file__).resolve().parents[2] / "bench"
ROOMS = ("bathroom", "bedroom", "children_room", "gallery", "kitchen", "library", "living_room", "waiting_room")
ROOMS_R1 = ("dining_room", "office")
SPLITS = ("dev", "test")
PUBLIC_KEYS = ("instance_id", "room_type", "query", "persona")
_ECLECTIC_ID = re.compile(r"_e\d+_p\d+$")
VERSIONS = {"v2": {"schema": "schema_v2", "profiles": "profiles_v2", "instances": "instances_v2"},
            "v3": {"schema": "schema_v3", "profiles": "profiles_v3", "instances": "instances_v3"},
            "v4": {"schema": "schema_v3", "profiles": "profiles_v4", "instances": "instances_v4"},
            "v4m": {"schema": "schema_v3", "profiles": "profiles_v4_mixed", "instances": "instances_v4_mixed"},
            "v4b": {"schema": "schema_v3", "profiles": "profiles_v4", "instances": "instances_v4b"},

            "v5l2": {"schema": "schema_v3", "schema_v5": "schema_v5d", "profiles": "profiles_v5_l2", "instances": "instances_v5_l2"},
            "v5l2b": {"schema": "schema_v3", "schema_v5": "schema_v5d", "profiles": "profiles_v5_l2", "instances": "instances_v5_l2b"},
            "v5l3": {"schema": "schema_v3", "schema_v5": "schema_v5d", "profiles": "profiles_v5_l3", "instances": "instances_v5_l3"},
            "v5l3b": {"schema": "schema_v3", "schema_v5": "schema_v5d", "profiles": "profiles_v5_l3", "instances": "instances_v5_l3b"},

            "v4_r1": {"schema": "schema_v3", "profiles": "profiles_room1_v4", "instances": "instances_room1_v4", "rooms": ROOMS_R1},
            "v4m_r1": {"schema": "schema_v3", "profiles": "profiles_room1_v4_mixed", "instances": "instances_room1_v4_mixed",
                       "rooms": ROOMS_R1},
            "v4b_r1": {"schema": "schema_v3", "profiles": "profiles_room1_v4", "instances": "instances_room1_v4b", "rooms": ROOMS_R1},
            "v4_10": {"schema": "schema_v3", "parts": ("v4", "v4_r1")},
            "v4m_10": {"schema": "schema_v3", "parts": ("v4m", "v4m_r1")},
            "v4b_10": {"schema": "schema_v3", "parts": ("v4b", "v4b_r1")}}


def _rooms_of(v: str) -> tuple[str, ...]:
    spec = VERSIONS[v]
    return tuple(r for p in spec["parts"] for r in _rooms_of(p)) if "parts" in spec else tuple(spec.get("rooms", ROOMS))


VERSION_ROOMS = {v: _rooms_of(v) for v in VERSIONS}

BASE_VERSION = {"v4_r1": "v4", "v4m_r1": "v4m", "v4b_r1": "v4b", "v4_10": "v4", "v4m_10": "v4m", "v4b_10": "v4b"}


V4_FAMILY = ("v4", "v4m", "v4b") + tuple(BASE_VERSION)
V5_FAMILY = ("v5l2", "v5l2b", "v5l3", "v5l3b")
V5_LEVEL = {"v5l2": "L2", "v5l2b": "L2", "v5l3": "L3", "v5l3b": "L3"}
V5_FORM = {"v5l2": "explicit", "v5l2b": "implicit", "v5l3": "explicit", "v5l3b": "implicit"}
V5_UNSPEC = "unspecified"

V5_SECTIONS = (("count_slots", "object_count"), ("relation_slots", "relation"), ("attribute_slots", "object_attribute"))
DEFAULT_VERSION = "v2"
KINDS = ("coherent", "mixed")
_version: str | None = None


def set_version(version: str | None) -> None:
    global _version
    if version is not None and version not in VERSIONS:
        raise ValueError(f"unknown benchmark version {version!r}; expected one of {tuple(VERSIONS)}")
    _version = version


def bench_version(version: str | None = None) -> str:
    v = version or _version or os.environ.get("PS2_BENCH_VERSION") or DEFAULT_VERSION
    if v not in VERSIONS:
        raise ValueError(f"unknown benchmark version {v!r}; expected one of {tuple(VERSIONS)}")
    return v


def rooms(version: str | None = None) -> tuple[str, ...]:
    return VERSION_ROOMS[bench_version(version)]


def base_version(version: str | None = None) -> str:
    v = version or bench_version()
    return BASE_VERSION.get(v, v)


_INSTANCE_ROOM = re.compile(r"^(?P<room>[a-z_]+?)_[gm]\d+_p\d+$")


def _folder_version(v: str, room: str) -> str:
    parts = VERSIONS[v].get("parts")
    if not parts:
        return v
    for p in parts:
        if room in VERSION_ROOMS[p]:
            return p
    raise ValueError(f"unknown room {room!r} for benchmark {v}; expected one of {VERSION_ROOMS[v]}")


def _instance_folder_version(v: str, instance_id: str) -> str:
    if not VERSIONS[v].get("parts"):
        return v
    m = _INSTANCE_ROOM.match(instance_id)
    if not m:
        raise ValueError(f"benchmark {v}: instance id {instance_id!r} is not <room>_g<k>_p<j> or <room>_m<k>_p<j>")
    return _folder_version(v, m.group("room"))


def _instance_paths(v: str, root: Path) -> list[Path]:
    parts = VERSIONS[v].get("parts")
    if not parts:
        return sorted((root / VERSIONS[v]["instances"]).glob("*.json"))
    return sorted((p for q in parts for p in (root / VERSIONS[q]["instances"]).glob("*.json")), key=lambda p: p.name)


def _read(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_schema(room: str, root: Path = BENCH_ROOT, version: str | None = None) -> dict:
    v = bench_version(version)
    if room not in VERSION_ROOMS[v]:
        raise ValueError(f"unknown room {room!r}; expected one of {VERSION_ROOMS[v]}")
    d = _read(root / VERSIONS[v]["schema"] / f"{room}.json")
    if d.get("scene_type") != room:
        raise ValueError(f"schema file of {room} names scene_type {d.get('scene_type')!r}")
    if v in V4_FAMILY:
        d.update(version=v, schema_version="v3")
    if v in V5_FAMILY:
        d = merge_v5(d, _read(root / VERSIONS[v]["schema_v5"] / f"{room}.json"), v)
    return d


def _count_definition(spec: dict) -> str:
    cat = spec["category"]
    plural = cat.replace("_", " ") + "s"
    for v, s in (spec.get("descriptions") or {}).items():
        m = re.match(r"^Exactly 2 (.+) in the room\.$", s or "")
        if m:
            plural = m.group(1)
            break
    where = "pieces mounted on the walls" if spec.get("placement") == "wall_mount" else \
        "pieces standing on the floor; items that stand on other furniture are not counted"
    return f"The number of {plural} in the room ({where})."


def merge_v5(base: dict, s5: dict, version: str) -> dict:
    room = base["scene_type"]
    if s5.get("scene_type") != room:
        raise ValueError(f"schema_v5 file of {room} names scene_type {s5.get('scene_type')!r}")
    if s5.get("base_schema", "schema_v3") != "schema_v3":
        raise ValueError(f"schema_v5 file of {room} extends {s5.get('base_schema')!r}, not schema_v3")
    d = dict(base)
    for k in ("attributes", "descriptions", "definitions", "groups"):
        d[k] = dict(base.get(k) or {})
    types = {a: "l1" for a in d["attributes"]}
    for section, default_type in V5_SECTIONS:
        for slot, spec in (s5.get(section) or {}).items():
            vals = list(spec["values"])
            if slot in d["attributes"]:
                raise ValueError(f"{room}: v5 slot {slot!r} ({section}) is already an attribute")
            if not vals or vals[0] != V5_UNSPEC or len(set(vals)) != len(vals):
                raise ValueError(f"{room}: v5 slot {slot!r} needs distinct values with {V5_UNSPEC!r} first")
            desc = dict(spec.get("descriptions") or {})
            if set(desc) != set(vals):
                raise ValueError(f"{room}: v5 slot {slot!r}: descriptions do not cover exactly its values")
            t = spec.get("type") or default_type
            d["attributes"][slot] = vals
            d["descriptions"][slot] = desc
            d["definitions"][slot] = spec.get("definition") or (_count_definition(spec) if t == "object_count" else
                                                                 f"The {slot.replace('_', ' ')} of the room.")
            d["groups"][slot] = t
            types[slot] = t
    d.update(version=version, schema_version="v3", level=V5_LEVEL[version], form=V5_FORM[version], slot_types=types,
             levels=s5.get("levels"))
    return d


def load_profiles(room: str, root: Path = BENCH_ROOT, version: str | None = None) -> list[dict]:
    v = bench_version(version)
    return _read(root / VERSIONS[_folder_version(v, room)]["profiles"] / f"{room}.json")["profiles"]


def load_instance(instance_id: str, root: Path = BENCH_ROOT, version: str | None = None) -> dict:
    v = bench_version(version)

    if v == "v2" and _ECLECTIC_ID.search(instance_id):
        return _read(root / "instances_eclectic_v1" / f"{instance_id}.json")
    return _read(root / VERSIONS[_instance_folder_version(v, instance_id)]["instances"] / f"{instance_id}.json")


def load_instances(split: str = "test", root: Path = BENCH_ROOT, room: str | None = None, version: str | None = None,
                   kind: str | None = None) -> list[dict]:
    v = bench_version(version)
    if split not in SPLITS + ("all",):
        raise ValueError(f"unknown split {split!r}; expected 'dev', 'test' or 'all'")
    if kind is not None and (v == "v2" or kind not in KINDS):
        raise ValueError(f"kind {kind!r} needs version 'v3' and one of {KINDS}")
    out = []
    for p in _instance_paths(v, root):
        d = _read(p)
        if (split == "all" or d["split"] == split) and (room is None or d["room_type"] == room) and \
                (kind is None or d.get("profile_kind") == kind):
            out.append(d)
    return out


def public_view(instance: dict) -> dict:
    return {k: instance[k] for k in PUBLIC_KEYS}


def amr(plan: dict, profile: dict) -> float:
    return sum(plan.get(a) == v for a, v in profile.items()) / len(profile)


def slot_types(schema: dict) -> dict[str, str]:
    return dict(schema.get("slot_types") or {a: "l1" for a in schema["attributes"]})


def amr_by_type(plan: dict, profile: dict, types: dict[str, str]) -> dict[str, float]:
    groups: dict[str, dict] = {}
    for a, v in profile.items():
        groups.setdefault(types[a], {})[a] = v
    return {t: amr(plan, sub) for t, sub in sorted(groups.items())}


if __name__ == "__main__":
    for ver in VERSIONS:
        if not all((BENCH_ROOT / VERSIONS[p]["instances"]).exists() for p in VERSIONS[ver].get("parts", (ver,))):
            continue
        for s in ("dev", "test"):
            xs = load_instances(s, version=ver)
            print(ver, s, len(xs), sorted({x["room_type"] for x in xs}) == sorted(VERSION_ROOMS[ver]))
        room = "kitchen" if "kitchen" in VERSION_ROOMS[ver] else VERSION_ROOMS[ver][0]
        sc = load_schema(room, version=ver)
        print(ver, f"{room} attributes", len(sc["attributes"]), "values", sum(map(len, sc["attributes"].values())))
