from __future__ import annotations

import math

from . import build

PI = math.pi
GAP_BED = 0.06
GAP_ARM = 0.04
SOFA_END = 0.33
GAP_TABLE = 0.03
STOOL_EDGE = 0.32
STOOL_STEP = 0.6
GAP_FOOT = 0.04

RULES = {
    "nightstand": ("bed_head", ("bed",), "bedroom3.py:158-160, 176-178; children_room3.py:791-793"),
    "side_table": ("seat_end", ("sofa", "armchair", "bed", "bench"), "living3.py:177-187; library3.py:470-475, 482-485"),
    "chair": ("at_table", ("desk", "dining_table", "table"),
              "kitchen3.py:567-578; living3.py:188-199; library3.py:502-516; children_room3.py:821-828, 841-844"),
    "stool": ("at_counter", ("kitchen_island", "bar_table", "piano", "table", "dining_table", "desk"),
              "kitchen3.py:551-566; children_room3.py:837-839"),
    "bench": ("bed_foot", ("bed",), "children_room3.py:815-817 (toy chest at the bed foot)"),
}


RULE_ROOMS = {"bench": ("bedroom",)}


def anchored(category: str, room: str | None = None) -> bool:
    if category not in RULES:
        return False
    return category not in RULE_ROOMS or room in RULE_ROOMS[category]


def anchor_types(category: str, spec: dict | None = None) -> tuple:
    rule, types, _ = RULES[category]
    if rule == "seat_end" and spec and spec.get("anchors"):
        return tuple(spec["anchors"])
    return types


def anchors(objs: list, types) -> list:
    return [a for a in objs if a.get("type") in types and not a.get("on") and not a.get("prop_of")
            and a.get("placement") != "wall_mounted" and a.get("layer") not in ("skin", "floor", "ceiling")]


def _world(A, u, v, yaw):
    dx, dy = build.rot(u, v, A["yaw"])
    return A["x"] + dx, A["y"] + dy, yaw


def _bed_head(A, w, d):
    bw, bd = A["size"][0], A["size"][1]
    for sgn in (-1, 1):
        yield _world(A, sgn * (bw / 2 + GAP_BED + w / 2), bd / 2 - d / 2, A["yaw"])


def _seat_end(A, w, d):
    if A.get("type") == "bed":
        yield from _bed_head(A, w, d)
        return
    aw = A["size"][0]
    off = aw / 2 + (w / 2 + GAP_ARM if A.get("type") == "armchair" else max(SOFA_END, w / 2 + GAP_ARM))
    for sgn in (-1, 1):
        yield _world(A, sgn * off, 0.0, A["yaw"])


def _at_table(A, w, d):
    tw, td = A["size"][0], A["size"][1]
    desk = A.get("type") == "desk"
    o = min(0.38, tw / 4 + 0.05)
    us = [0.0] if desk or tw < 2 * w + 0.1 else [-o, o]
    for sgn in (-1, 1):
        v = sgn * (td / 2 + d / 2 + GAP_TABLE)
        for u in us:
            yield _world(A, u, v, A["yaw"] + PI if sgn < 0 else A["yaw"])
    if not desk:
        for sgn in (-1, 1):
            yield _world(A, sgn * (tw / 2 + d / 2 + GAP_TABLE), 0.0, A["yaw"] + PI / 2 if sgn < 0 else A["yaw"] - PI / 2)


def _at_counter(A, w, d):
    aw, ad = A["size"][0], A["size"][1]
    n = max(1, int(aw / STOOL_STEP + 1e-9))
    row = [(i - (n - 1) / 2) * STOOL_STEP for i in range(n)]
    us = [0.0] + [u for u in row if abs(u) > 1e-9]
    e = max(STOOL_EDGE, d / 2 + GAP_TABLE)
    for sgn in (-1, 1):
        for u in us:
            yield _world(A, u, sgn * (ad / 2 + e), A["yaw"] + PI if sgn < 0 else A["yaw"])


def _bed_foot(A, w, d):
    bd = A["size"][1]
    yield _world(A, 0.0, -(bd / 2 + GAP_FOOT + d / 2), A["yaw"])


_RULE_FN = {"bed_head": _bed_head, "seat_end": _seat_end, "at_table": _at_table, "at_counter": _at_counter,
            "bed_foot": _bed_foot}


def pick_bounds(R, spec: dict, pk: dict) -> dict:
    if RULES[spec["category"]][0] != "bed_foot":
        return pk
    beds = anchors(R.objs, anchor_types(spec["category"], spec))
    if not beds:
        return pk
    lo, hi = pk.get("w") or (0.0, 99.0)
    return dict(pk, w=[lo, min(hi, max(A["size"][0] for A in beds))])


def poses(R, spec: dict, w: float, d: float) -> list:
    rule = RULES[spec["category"]][0]
    out = []
    for A in anchors(R.objs, anchor_types(spec["category"], spec)):
        out += [(x, y, yaw, A["id"]) for x, y, yaw in _RULE_FN[rule](A, w, d)]
    return out
