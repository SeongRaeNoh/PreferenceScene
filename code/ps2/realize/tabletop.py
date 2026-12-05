from __future__ import annotations

import copy
import math
import re

ZMAX = 1.25
INSET = 0.04
STEP = 0.06
_IDN = re.compile(r"^(.*)_(\d+)$")


def is_floor_level(o):
    return not o.get("on") and not o.get("prop_of") and o.get("placement") not in ("wall_mounted", "ceiling") \
        and o.get("layer") not in ("skin", "floor", "ceiling")


def supports(R, types):
    out = []
    for o in R.objs:
        if o.get("type") in types and is_floor_level(o) and o.get("z", 0.0) + o["size"][2] <= ZMAX \
                and o["size"][0] >= 0.2 + 2 * INSET and o["size"][1] >= 0.15 + 2 * INSET:
            out.append(o)
    return out


def items_on(R, S):
    return [o for o in R.objs if o.get("on") == S["id"]]


def _world(S, u, v):
    c, s = math.cos(S["yaw"]), math.sin(S["yaw"])
    return S["x"] + c * u - s * v, S["y"] + s * u + c * v


def spots(R, S, w, d, centre_first=False):
    hu, hv = S["size"][0] / 2 - INSET - w / 2, S["size"][1] / 2 - INSET - d / 2
    if hu < 0 or hv < 0:
        return []
    nu, nv = int(2 * hu / STEP), int(2 * hv / STEP)
    pts = [(-hu + i * (2 * hu / nu if nu else 0), -hv + j * (2 * hv / nv if nv else 0)) for i in range(nu + 1)
           for j in range(nv + 1)]
    if centre_first:
        pts.sort(key=lambda p: (round(math.hypot(*p), 3), p))
    else:
        occ = [o for o in items_on(R, S)]
        def key(p):
            x, y = _world(S, *p)
            dm = min((math.hypot(x - o["x"], y - o["y"]) for o in occ), default=9.0)
            return (-round(min(dm, 9.0), 2), round(abs(p[1]), 3), p)
        pts.sort(key=key)
    return [_world(S, u, v) for u, v in pts]


def put_on(R, o, S, x, y):
    o.update(x=round(x, 4), y=round(y, 4), yaw=S["yaw"], z=round(S.get("z", 0.0) + S["size"][2], 4), on=S["id"],
             placement="on_top")
    o.pop("nest", None)
    R.rest(o)
    return o


def free(R, o):
    return not R.conflict(o)


def _fit(a, S, spec):
    pk = spec.get("pick", {})
    w_hi = min(pk.get("w", [0.03, 0.45])[1], (S["size"][0] - 2 * INSET) * 0.45)
    d_hi = min(pk.get("d", [0.02, 0.45])[1], S["size"][1] - 2 * INSET)
    return a["size_w_m"] <= w_hi and a["size_d_m"] <= d_hi


def exemplar(R, spec, S):
    for o in R.objs:
        if o.get("type") in spec["types"] and o.get("on") and o["size"][0] <= (S["size"][0] - 2 * INSET) * 0.45 \
                and o["size"][1] <= S["size"][1] - 2 * INSET:
            m = _IDN.match(o["id"])
            return o, None, (m.group(1) if m else o["id"])
    pk = spec.get("pick", {})
    w = (pk.get("w", [0.03, 0.45])[0], min(pk.get("w", [0.03, 0.45])[1], (S["size"][0] - 2 * INSET) * 0.45))
    d = (pk.get("d", [0.02, 0.45])[0], min(pk.get("d", [0.02, 0.45])[1], S["size"][1] - 2 * INSET))
    if w[1] < w[0] or d[1] < d[0]:
        return None, None, spec["types"][0]
    a = R.pick(spec["types"][0], w=w, d=d, h=pk.get("h"), uniq=False)
    return None, a, spec["types"][0]


def new_item(R, spec, S):
    tmpl, a, base = exemplar(R, spec, S)
    if tmpl is None and a is None:
        return None
    w, d = (tmpl["size"][0], tmpl["size"][1]) if tmpl is not None else (a["size_w_m"], a["size_d_m"])
    for (x, y) in spots(R, S, w, d):
        if tmpl is not None:
            o = copy.deepcopy(tmpl)
            o["id"] = R.nid(base)
        else:
            role = "decor" if spec["types"][0] in ("vase", "candle") else None
            o = R.aobj(a, base, x, y, S["yaw"], S.get("z", 0.0) + S["size"][2], 1.0, role, on=S["id"],
                       placement="on_top")
        put_on(R, o, S, x, y)
        o["count_slot"] = spec["slot"]
        if free(R, o):
            R.objs.append(o)
            if not str(o.get("asset", "")).startswith("ps2:"):
                R.used.add(o["asset"])
            return o
        R.count[base] -= 1
    return None


def members(R, spec):
    return [o for o in R.objs if o.get("type") in spec["types"] and not o.get("prop_of")
            and o.get("layer") not in ("skin", "floor", "ceiling")]


def apply_count(R, spec, k):
    same = members(R, spec)
    before, added, removed = len(same), [], []
    if len(same) > k:
        objs = R.objs
        for o in reversed(same):
            if len(same) - len(removed) <= k:
                break
            if not any(b.get("on") == o["id"] or b.get("prop_of") == o["id"] or o["id"] in b.get("nest", ())
                       for b in objs if b is not o):
                removed.append(o["id"])
        R.objs[:] = [o for o in R.objs if o["id"] not in set(removed)]
    elif len(same) < k:
        for _ in range(k - len(same)):
            sup = supports(R, spec["supports"])
            sup.sort(key=lambda S: (len(items_on(R, S)), spec["supports"].index(S["type"])))
            placed = None
            for S in sup:
                placed = new_item(R, spec, S)
                if placed is not None:
                    break
            if placed is None:
                break
            added.append(placed["id"])
    after = len(members(R, spec))
    return {"target": k, "before": before, "after": after, "added": added, "removed": removed, "ok": after == k}
