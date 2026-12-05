from __future__ import annotations

from dataclasses import dataclass

from ..core.mesh import MeshBuilder

GV = 1
CAT = "placeholder"


@dataclass(frozen=True)
class Params:
    pass


PARAMS: dict = {}


def constrain(room, plan, slot=None) -> dict:
    return {}


def dims(params, envelope):
    return tuple(float(x) for x in envelope)


def _vol(p):
    s = p.get("s")
    if s:
        return s[0] * s[1] * s[2]
    r = max(p.get("r") or 0.0, p.get("r2") or 0.0)
    return r * r * float(p.get("h") or p.get("r") or 0.0)


def materials(params, P, M, slot=None) -> dict:
    kit = (slot.kit if slot is not None else None) or {}
    proc = kit.get("proc") or {}
    mats, parts = proc.get("mats") or {}, proc.get("parts") or []
    out = {}
    if parts:
        big = max(parts, key=_vol)
        out["frame"] = dict(mats.get(big["m"]) or {"rgb": [0.6, 0.6, 0.6], "rough": 0.6})
    else:
        out["frame"] = {"rgb": [0.6, 0.6, 0.6], "rough": 0.6}
    for k, m in mats.items():
        if m and float(m.get("emit") or 0) > 0:
            out["emit"] = dict(m)
            break
    return out


def mesh(params, dims, seed):
    w, d, h = dims
    mb = MeshBuilder()
    mb.box([-w / 2, -d / 2, 0], [w / 2, d / 2, h], "frame", part="box")
    return mb.build()


def parts(dims) -> list:
    w, d, h = dims
    return [{"p": "box", "c": [0.0, 0.0, round(h / 2, 4)], "s": [round(w, 4), round(d, 4), round(h, 4)], "rz": 0.0,
             "m": "frame"}]
