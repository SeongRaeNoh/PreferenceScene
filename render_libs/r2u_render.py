from __future__ import annotations

import json
import os
import threading

FORMAT = "r2u-scene/0"
ROOM_TYPES = ("living", "bedroom", "dining", "office")

PLACEMENT_FROM_ASSET = {"floor": "free", "wall": "wall_mounted", "onObject": "on_top", "ceiling": "ceiling"}
DEFAULT_LIGHTING = {"ceiling_cct_K": 3500.0, "ceiling_W": 200.0, "lamps_on": False, "window_W": 250.0,
                    "window_cct_K": 6000.0, "hdri": "ph:aft_lounge", "hdri_strength": 0.4}


def prefscene_root() -> str:
    return os.environ.get("PREFSCENE_ROOT", os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")))


_ASSET_INFO: dict | None = None
_ASSET_LOCK = threading.Lock()


def asset_info() -> dict:
    global _ASSET_INFO
    with _ASSET_LOCK:
        if _ASSET_INFO is None:
            out = {}
            with open(os.path.join(prefscene_root(), "assets", "asset_table.jsonl")) as fh:
                for line in fh:
                    r = json.loads(line)
                    out[r["uid"]] = {"type": r.get("type"), "placement": r.get("placement"),
                                     "size": [r.get("size_w_m"), r.get("size_d_m"), r.get("size_h_m")]}
            _ASSET_INFO = out
        return _ASSET_INFO


def _tint(v):
    return None if v is None else tuple(float(x) for x in v)


def convert(scene: dict):
    from facet.core.schema import (NEUTRAL_TINT, CamSpec, Door, Layout, LayoutSpec, Lighting, ObjectSpec, Pose,
                                   RoomSpec, SceneSpec, SchemaError, Shell, Surface, Window)
    if scene.get("format", FORMAT) != FORMAT:
        raise ValueError(f"format must be {FORMAT!r}")
    room = scene["room"]
    rt = room["room_type"]
    if rt not in ROOM_TYPES:
        raise ValueError(f"room_type must be one of {ROOM_TYPES}")
    if "benchmark_shell" in room:
        raise ValueError("room.benchmark_shell is not supported; give room.polygon")
    shell = Shell(shell_id=str(room.get("shell_id", "r2u")), room_type=rt,
                  polygon=tuple((float(p[0]), float(p[1])) for p in room["polygon"]),
                  height=float(room.get("height", 2.7)),
                  doors=tuple(Door(**d) for d in room.get("doors", [])),
                  windows=tuple(Window(**w) for w in room.get("windows", [])))
    wall = Surface(mat=room["wall"]["material"], hsv_tint=_tint(room["wall"].get("hsv_tint")) or NEUTRAL_TINT)
    floor = Surface(mat=room["floor"]["material"], hsv_tint=_tint(room["floor"].get("hsv_tint")) or NEUTRAL_TINT)
    rug = rug_pose = None
    if room.get("rug"):
        g = room["rug"]
        rug = Surface(mat=g["material"], hsv_tint=_tint(g.get("hsv_tint")) or NEUTRAL_TINT)
        rug_pose = Pose(x=float(g["x"]), y=float(g["y"]), z=0.0, yaw=float(g.get("yaw", 0.0)),
                        size=(float(g["size"][0]), float(g["size"][1]), 0.01))
    lighting = Lighting(**{**DEFAULT_LIGHTING, **scene.get("lighting", {})})
    info = asset_info()
    objs, poses, id2eid = [], {}, {}
    for i, o in enumerate(scene.get("objects", []), start=1):
        oid = str(o["id"])
        if oid in id2eid:
            raise ValueError(f"duplicate object id {oid!r}")
        eid = f"o{i}"
        id2eid[oid] = eid
        a = info.get(o["asset"])
        if a is None:
            raise ValueError(f"object {oid!r}: unknown asset uid {o['asset']!r}")
        typ = o.get("type") or a["type"]
        plc = o.get("placement") or PLACEMENT_FROM_ASSET.get(a["placement"], "free")
        size = o.get("size") or a["size"]
        objs.append(ObjectSpec(eid=eid, slot="r2u", type=typ, asset=o["asset"], placement=plc,
                               hsv_tint=_tint(o.get("hsv_tint")), scale=1.0, origin="generator"))
        poses[eid] = Pose(x=float(o["x"]), y=float(o["y"]), z=float(o.get("z", 0.0)), yaw=float(o.get("yaw", 0.0)),
                          size=tuple(float(s) for s in size))
    if rug_pose is not None:
        poses["rug"] = rug_pose
    spec = SceneSpec(room=RoomSpec(shell=shell, wall=wall, floor=floor, rug=rug), lighting=lighting,
                     layout=LayoutSpec.default(rt), objects=tuple(objs))
    try:
        spec.validate()
        layout = Layout(spec_hash=spec.spec_hash(), seed=0, poses=poses)
        layout.validate(spec)
    except SchemaError as e:
        raise ValueError(f"invalid scene: {e}") from None
    views = []
    for v in scene.get("views", ["cutaway", "eye_A", "eye_B"]):
        if isinstance(v, str):
            views.append(CamSpec(kind=v))
        else:
            kind = v["kind"]
            focus = id2eid[v["object"]] if kind == "focus" else None
            views.append(CamSpec(kind=kind, focus_eid=focus, width=v.get("width"), height=v.get("height"),
                                 samples=v.get("samples"), params=v.get("params", {})))
    return spec, layout, views, id2eid, scene.get("quality", "sim")


def result_json(res, id2eid: dict) -> dict:
    eid2id = {e: i for i, e in id2eid.items()}
    views = []
    for v in res.views:
        key = v.cam.key
        if key.startswith("focus:"):
            key = "focus:" + eid2id.get(key[6:], key[6:])
        views.append({"key": key, "rgb": v.rgb, "index": v.index, "width": v.width, "height": v.height,
                      "shares": {eid2id.get(k, k): s for k, s in v.shares.items()}})
    meta = dict(res.meta)
    return {"format": FORMAT, "quality": res.quality, "views": views, "tile": res.tile,
            "warnings": list(meta.get("warnings", [])), "cached": bool(meta.get("cached", False))}
