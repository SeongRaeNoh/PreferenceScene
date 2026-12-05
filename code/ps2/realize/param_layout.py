from __future__ import annotations

import colorsys
import itertools
import math
from dataclasses import dataclass
from typing import Callable

from . import build as B, core, spec3, view
from .rooms import PI, decor_on_tops, floor_plants, hanging_plants, hints, perimeter_spots


WALL_NAME = {0: "front", 1: "right", 2: "back", 3: "left"}
CORNER_XY = {"back_left": (0, 1, 1, -1), "back_right": (1, 1, -1, -1), "front_left": (0, 0, 1, 1),
             "front_right": (1, 0, -1, 1)}


CORNER_END = {2: {"back_left": "lo", "back_right": "hi"}, 3: {"back_left": "hi", "front_left": "lo"},
              1: {"back_right": "hi", "front_right": "lo"}, 0: {"front_left": "lo", "front_right": "hi"}}

SIDE_WALL = {(2, "lo"): 3, (2, "hi"): 1, (3, "lo"): 0, (3, "hi"): 2, (1, "lo"): 0, (1, "hi"): 2, (0, "lo"): 3,
             (0, "hi"): 1}


WIN_GAP = 0.22
DOOR_GAP = 0.1
END_GAP = 0.05
PIECE_GAP = 0.05
KEEPOUT_GAP = 0.02
NEAR_WALL = 0.02
MIN_RUN = 0.6
EYE_MIN_D = 1.2
BAND_D, BAND_DROP, BAND_OVER = 0.12, 0.13, 0.3
TOPK, MAX_TRIES = 3, 400
KIND_TRIES = 100

LOG_EPS = 1e-3
NAMED_P = 0.5


FOCUS_P = 0.9


def wall_pose(R, wall, a, half, gap):
    if wall == 2:
        return a, R.D - half - gap, 0.0
    if wall == 3:
        return half + gap, a, PI / 2
    if wall == 0:
        return a, half + gap, PI
    return R.W - half - gap, a, -PI / 2


def wall_s(R, wall, a):
    return {2: R.W - a, 3: R.D - a, 1: a, 0: a}[wall]


def local(o, dx, dy):
    c, s = math.cos(o["yaw"]), math.sin(o["yaw"])
    return o["x"] + c * dx - s * dy, o["y"] + s * dx + c * dy


def proj(R, wall, o):
    (px, py), (ux, uy), (nx, ny), _ = core.wall_frame(R.sh, wall)
    cs = core.corners(o)
    ss = [(x - px) * ux + (y - py) * uy for x, y in cs]
    ds = [(x - px) * nx + (y - py) * ny for x, y in cs]
    return min(ss), max(ss), min(ds)


def parts_clear(o, k, pad=0.01) -> bool:
    if not o.get("proc"):
        return False
    for p in o["proc"]["parts"]:
        c, e = core._part_ext(p)
        x, y = local(o, c[0], c[1])
        q = {"x": x, "y": y, "yaw": o["yaw"], "z": o.get("z", 0.0) + c[2] - e[2], "size": [2 * e[0], 2 * e[1], 2 * e[2]]}
        if core.overlap(q, k, pad):
            return False
    return True


def clear_keepouts(R, o, pad=0.01) -> bool:
    hit = [k for k in R.ko if core.overlap(o, k, pad)]
    if hit and all(parts_clear(o, k) for k in hit):
        o["ko_ok"] = True
        return True
    return False


def curtain_band(R):
    out = []
    for (w, o, wd, sill, h) in R.sh["windows"]:
        x, y, yaw = core.on_wall(R.sh, w, o + wd / 2, BAND_D, 0.0)
        z0 = max(0.0, sill - BAND_DROP)
        out.append({"id": f"curtain_band_{w}", "x": x, "y": y, "yaw": yaw, "z": z0,
                    "size": [wd + BAND_OVER, BAND_D, R.H - z0]})
    return out


def eye_near(cam, o, n=4) -> float:
    c, s_ = math.cos(o["yaw"]), math.sin(o["yaw"])
    hw, hd, h = o["size"][0] / 2, o["size"][1] / 2, o["size"][2]
    best = 1e9
    for i in range(n):
        for j in range(n):
            for k in range(n):
                dx, dy = -hw + 2 * hw * i / (n - 1), -hd + 2 * hd * j / (n - 1)
                q = cam.proj((o["x"] + c * dx - s_ * dy, o["y"] + s_ * dx + c * dy, o.get("z", 0.0) + h * k / (n - 1)))
                if q is not None and abs(q[0]) <= 1.0 and abs(q[1]) <= 1.0:
                    best = min(best, q[2])
    return best


def hard_fails(R, cam, o, name, parts=False) -> list:
    out = []
    if any(core.overlap(o, k, 0.01) and not (parts and parts_clear(o, k)) for k in curtain_band(R)):
        out.append(f"{name}:curtain_band")
    if eye_near(cam, o) < EYE_MIN_D:
        out.append(f"{name}:eye_near")
    return out


def runs(R, wall, depth, gaps=None):
    gaps = gaps or {}
    L = R.wall_len(wall)
    blocked = []
    for (w, s0, s1, z0, z1, kind) in core.openings(R.sh):
        if w == wall:
            g = WIN_GAP if kind == "window" else DOOR_GAP
            blocked.append((s0 - g, s1 + g))
    for o in list(R.objs) + list(R.ko):
        if o.get("layer") in ("floor", "ceiling", "skin") or o.get("placement") in ("on_top", "wall_mounted"):
            continue
        s0, s1, dmin = proj(R, wall, o)
        if dmin < depth + NEAR_WALL:
            t = o.get("type")
            g = gaps[t] if t in gaps else KEEPOUT_GAP if o["id"].startswith("keepout") else PIECE_GAP
            blocked.append((s0 - g, s1 + g))
    out, cur = [], END_GAP
    for (b0, b1) in sorted(blocked):
        if b0 > cur:
            out.append((cur, min(b0, L - END_GAP)))
        cur = max(cur, b1)
    if cur < L - END_GAP:
        out.append((cur, L - END_GAP))
    return [(a, b) for (a, b) in out if b - a >= MIN_RUN - 1e-9]


def zone(R, wall, depth, near=None, gaps=None):
    rs = runs(R, wall, depth, gaps)
    if not rs:
        return None
    cam = view.EyeCam(R.sh)

    def far(r):
        x, y, _ = core.on_wall(R.sh, wall, (r[0] + r[1]) / 2, 0.3, 0.0)
        return math.hypot(x - cam.o[0], y - cam.o[1])
    if near is not None:
        b0, b1 = near
        r = min(rs, key=lambda r: (round(max(0.0, r[0] - b1, b0 - r[1]), 2), -round(r[1] - r[0], 2), -far(r)))
    else:
        r = min(rs, key=lambda r: (-round(r[1] - r[0], 2), -far(r)))
    return (wall, r[0], r[1])


def curtain_extra(R):
    ex = 0.3
    for (w, o, wd, sill, h) in R.sh["windows"]:
        for ob in R.objs:
            if ob.get("placement") in ("on_top", "wall_mounted") or ob.get("layer"):
                continue
            s0, s1, dmin = proj(R, w, ob)
            if dmin >= 0.11 - 1e-6:
                continue
            gap = (o - s1) if s1 <= o + 0.8 else (s0 - (o + wd))
            ex = min(ex, max(0.0, 2 * (gap - 0.08)))
    return round(ex, 4)


def floor_spots(R):
    cam = view.EyeCam(R.sh)
    out = []
    for (x, y) in perimeter_spots(R, 0.42):
        probe = {"id": "probe", "x": x, "y": y, "yaw": 0.0, "z": 0.0, "size": [0.36, 0.36, 1.2]}
        if R.conflict(probe):
            continue
        q = cam.proj((x, y, 0.6))
        vis = q is not None and abs(q[0]) < 0.9 and abs(q[1]) < 0.9
        out.append((0 if vis else 1, -(q[2] if q else 0.0), round(x, 4), round(y, 4)))
    out.sort()
    return [(x, y) for _, _, x, y in out]


def scratch(R, keep=(), setup=hints):
    R2 = B.Room(R.P, rest=True)
    setup(R2)
    for k in keep:
        setattr(R2, k, getattr(R, k))
    return R2


@dataclass(frozen=True)
class LayoutSpace:
    values: dict
    geo_keys: tuple
    presets: dict
    arrange: Callable
    consistent: Callable = lambda lp: True
    keep: tuple = ()
    setup: Callable = hints
    groups: tuple = ()
    kinds: tuple = ()
    counts: tuple = ()


    kind_tries: int | None = None

    @property
    def keys(self) -> tuple:
        return tuple(self.values)

    def group_keys(self) -> tuple:
        if not self.groups:
            return (tuple(self.geo_keys),)
        gk = tuple(tuple(keys) for _n, keys, _p in self.groups)
        assert sorted(k for g in gk for k in g) == sorted(self.geo_keys), "groups must cover the geo keys once"
        return gk


def named(space: LayoutSpace, lp: dict, rank: dict) -> tuple:
    return tuple(k for k in space.geo_keys if rank.get(k) and float(rank[k].get(lp[k], 0.0)) > NAMED_P)


def ranked(space: LayoutSpace, lp: dict, rank: dict) -> list:
    opts = []
    for k in space.geo_keys:
        pr = rank.get(k)
        if pr:
            vals = sorted(pr, key=lambda v: (-pr[v], space.values[k].index(v)))[:TOPK]
            if lp[k] not in vals:
                vals = [lp[k]] + vals[:TOPK - 1]
            opts.append([(v, math.log(float(pr.get(v, 0.0)) + LOG_EPS)) for v in vals])
        else:
            opts.append([(lp[k], 0.0)])
    idx = {k: i for i, k in enumerate(space.geo_keys)}
    nm_all = named(space, lp, rank)
    kd = [idx[k] for k in nm_all if k in space.kinds]
    nm = [idx[k] for k in nm_all if k not in space.kinds]
    s_lp = {i: opts[i][[v for v, _ in opts[i]].index(lp[space.geo_keys[i]])][1] for i in nm + kd}
    fixed = set(nm) | set(kd)
    free = [[idx[k] for k in g if idx[k] not in fixed] for g in space.group_keys()]
    pos = [{v: j for j, (v, _) in enumerate(o)} for o in opts]

    def key(c):
        kch = [i for i in kd if c[i][0] != lp[space.geo_keys[i]]]
        cost = sum(s_lp[i] - c[i][1] for i in nm if c[i][0] != lp[space.geo_keys[i]])
        out = [len(kch), round(sum(s_lp[i] - c[i][1] for i in kch), 9), round(cost, 9)]
        for g in free:
            out.append(-sum(c[i][1] for i in g))
            out.append(tuple(pos[i][c[i][0]] for i in g))
        return out
    return sorted(itertools.product(*opts), key=key)


def solve(R, space: LayoutSpace, raw: dict, preset: str):
    base = space.presets[preset]
    lp = dict(base)
    lp.update({k: raw[k] for k in space.keys if k in raw})
    if raw.get("hex"):
        lp["hex"] = raw["hex"]
    rank = raw.get("rank") or {}
    combos = ranked(space, lp, rank)
    first = {k: lp[k] for k in space.geo_keys}
    nm = named(space, lp, rank)
    trace = {"first": first, "named": list(nm), "tries": 0, "pruned": 0, "capped": 0, "fails": []}
    kinds = [k for k in nm if k in space.kinds]
    per_kind = {}
    groups = space.groups
    gof = {p: g for g, (_n, _k, prefixes) in enumerate(groups) for p in prefixes}
    dead = set()
    for c in combos:
        cand = dict(lp, **{k: v for k, (v, _) in zip(space.geo_keys, c)})
        if not space.consistent(cand):
            continue
        if groups:
            pre = tuple(tuple(cand[k] for k in keys) for _n, keys, _p in groups)
            if any(pre[:g + 1] in dead for g in range(len(groups))):
                trace["pruned"] += 1
                continue
        if trace["tries"] >= MAX_TRIES:
            break
        kk = tuple(cand[k] for k in kinds)
        if per_kind.get(kk, 0) >= (KIND_TRIES if space.kind_tries is None else space.kind_tries):
            trace["capped"] += 1
            continue
        per_kind[kk] = per_kind.get(kk, 0) + 1
        trace["tries"] += 1
        f = space.arrange(scratch(R, space.keep, space.setup), cand, None)
        if not f:
            trace["chosen"] = {k: cand[k] for k in space.geo_keys}
            trace["changed"] = sorted(k for k in space.geo_keys if cand[k] != first[k])
            trace["named_changed"] = sorted(k for k in nm if cand[k] != first[k])
            return cand, trace
        if groups:
            gs = [gof[x.split(":")[0]] for x in f if x.split(":")[0] in gof]
            if gs:
                dead.add(pre[:min(gs) + 1])
        if len(trace["fails"]) < 5:
            trace["fails"].append({"params": {k: cand[k] for k in space.geo_keys}, "why": f})
    trace["fallback"] = preset
    return dict(base, **{k: v for k, v in lp.items() if k not in space.geo_keys}), trace


def place(R, space: LayoutSpace, raw: dict, preset: str):
    if not any(k in raw for k in space.keys):
        space.arrange(R, space.presets[preset], preset)
        return None
    if raw.get("strict"):
        lp = dict(space.presets[preset], **{k: raw[k] for k in space.keys if k in raw})
        trace = {"strict": True}
    else:
        lp, trace = solve(R, space, raw, preset)
    if not space.consistent(lp):
        trace["inconsistent"] = True
        lp = dict(space.presets[preset])
    if not raw.get("strict"):
        lp, trace = _keep_base(R, space, raw, preset, lp, trace)
    same = all(lp[k] == space.presets[preset][k] for k in space.geo_keys)
    f = space.arrange(R, lp, preset if same and not raw.get("strict") else None)
    trace["placed"] = {k: lp[k] for k in space.keys}
    trace["fails_final"] = f
    R.meta3 = trace
    return trace


def _keep_base(R, space: LayoutSpace, raw: dict, preset: str, lp: dict, trace: dict):
    from . import param_keep as PK
    base = space.presets[preset]
    own = PK.space_keys(R.P, space, base)
    if not own:
        return lp, trace
    changed = {k: [lp[k], base[k]] for k in own if lp.get(k) != base[k] and PK.differs(space, k, base, R.P, lp.get(k))}
    if not changed:
        return lp, trace
    raw2 = {k: v for k, v in raw.items() if k != "rank"}
    raw2.update({k: base[k] if k in changed else lp[k] for k in own})

    rank2 = {k: v for k, v in (raw.get("rank") or {}).items() if k not in own}
    if rank2:
        raw2["rank"] = rank2
    lp2, trace2 = solve(R, space, raw2, preset)
    if not space.consistent(lp2):
        trace2["inconsistent"] = True
        lp2 = dict(base)
    trace2["keep"] = {"mode": PK.BASE_KINDS_COUNTS, "changed": changed,
                      "owners": {k: list(own[k]) for k in changed}}
    keep3 = getattr(R, "keep3", None)
    if keep3 is None:
        keep3 = R.keep3 = {}
    for k, (old, new) in changed.items():
        for a in own[k]:
            keep3.setdefault(a, {})[k] = [old, new]
    return lp2, trace2


def __getattr__(name):
    if name == "Kit" or name.startswith("KIT") or name in _MOVED_TO_KITS:
        import importlib
        return getattr(importlib.import_module(".param_kits", __package__), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def shade(h: str, dl: float) -> str:
    hh, ll, ss = colorsys.rgb_to_hls(*core.hex2rgb(h))
    r, g, b = colorsys.hls_to_rgb(hh, min(1.0, max(0.0, ll + dl)), ss)
    return "#" + "".join(f"{int(round(max(0.0, min(1.0, c)) * 255)):02x}" for c in (r, g, b))


@dataclass(frozen=True)
class ParamSpec:
    questions: dict
    finish: Callable | None = None
    needs_hex: frozenset = frozenset()
    room_text: str = ""
    name: str = ""


def focus_rule(ov, ch, probs, at_least=None, clear=None, key="focus"):
    f = ch.get(key)
    rule = (at_least or {}).get(f)
    if rule:
        prm, zero, low = rule
        if ov[prm] == zero and probs[prm][zero] < FOCUS_P:
            ov[prm] = low
    elif f in (clear or {}):
        ov.update(clear[f])
    return ov


_MOVED_TO_KITS = frozenset({'param_questions', 'param_override', 'resolve_param', 'check_spec', 'DECOR_VALUES', 'ART_W', 'TOP_CATS', 'GALLERY_KINDS', 'palettes', 'vase_mat', 'floor_vase_p', 'decor_param', 'DECOR_Q', 'DECOR_EXTRA', 'DECOR_FOCUS', 'DECOR_CLEAR', 'decor_finish', 'DECOR_SPEC'})


def shell_text(room) -> str:
    sh = core.SHELLS[room]
    ws = sorted({w for (w, *_r) in sh["windows"]})
    win = " and ".join(f"the {WALL_NAME[w]} wall" for w in ws)
    n = len(sh["windows"])
    return (f"The room has a door in the {WALL_NAME[sh['door'][0]]} wall and {'one window' if n == 1 else f'{n} windows'}"
            f" in {win}; the back wall faces the door.")
