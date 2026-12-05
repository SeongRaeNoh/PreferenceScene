from __future__ import annotations

import colorsys
import gzip
import hashlib
import json
import math
import os
from functools import lru_cache

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
STYLES = ["mid_century_modern", "scandinavian", "japandi", "modern_minimalist", "contemporary", "industrial",
          "rustic_farmhouse", "bohemian", "traditional_classic", "art_deco_glam", "coastal", "victorian_antique",
          "french_country", "asian_oriental", "retro_pop", "kids_playful", "none"]
MATERIALS = ["wood", "metal", "glass", "fabric", "leather", "plastic", "stone", "ceramic", "wicker", "paper",
             "plant", "other"]
COLOURS = ["white", "cream_beige", "grey", "black", "brown_wood", "red", "orange", "yellow", "green", "blue",
           "purple", "pink", "metallic", "multicolour"]
FRONT_OK = {"vlm_confirmed", "vlm_fixed", "geo_confirmed", "geo_fixed"}
FRONT_TYPES = {"sofa", "armchair", "chair", "office_chair", "bed", "desk", "dresser", "wardrobe", "tv_stand", "tv",
               "bookshelf", "sideboard", "cabinet", "nightstand", "piano", "fridge", "stove", "toilet",
               "bathroom_sink", "reception_desk", "rocking_chair", "bench", "kitchen_cabinet", "fireplace",
               "computer", "shelf", "console_table", "file_cabinet", "display_case", "vanity", "washing_machine"}


@lru_cache(maxsize=1)
def catalog() -> dict:
    d = json.load(gzip.open(os.path.join(DATA, "catalog_v1.json.gz"), "rt"))
    retired = {json.loads(l)["uid"] for l in open(os.path.join(DATA, "asset_qa_retired_v3.1.jsonl"))}
    pools: dict[str, list] = {}
    for a in d["assets"]:
        ok = (not a.get("junk")) and a["uid"] not in retired and (a.get("thumb_type_rank") or 0) <= 1 \
            and a.get("size_source") != "thor_bbox_suspect" and (a.get("tris") or 0) <= 400000 \
            and (a.get("glb_bytes") or 0) <= 45e6 and (a.get("jev_plausible") or 1) >= 0.4
        if a["type"] in FRONT_TYPES and a.get("orient_status") not in FRONT_OK:
            ok = False
        if ok:
            pools.setdefault(a["type"], []).append(a)
    for v in pools.values():
        v.sort(key=lambda a: a["uid"])
    d["pools"] = pools
    d["mat_by_id"] = {m["id"]: m for m in d["materials"]}
    d["curtain_by_fabric"] = {c["fabric"]: c for c in d["curtains"]}
    return d


def pool(t: str) -> list:
    return catalog()["pools"].get(t, [])


def _probs(a, key, labels):
    p = a.get(key)
    if isinstance(p, dict):
        return [float(p.get(l, 0.0) or 0.0) for l in labels]
    if isinstance(p, list) and len(p) == len(labels):
        return [float(x or 0.0) for x in p]
    return [1.0 / len(labels)] * len(labels)


def apply_tint(srgb, t) -> list:
    if not t:
        return list(srgb)
    h, s, v = colorsys.rgb_to_hsv(*_lin(srgb))
    r, g, b = colorsys.hsv_to_rgb((h + t[0]) % 1.0, min(1.0, s * t[1]), v * t[2])
    enc = lambda x: 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055
    return [max(0.0, min(1.0, enc(max(0.0, c)))) for c in (r, g, b)]


def asset_score(a: dict, prefs: dict) -> float:
    s = 0.0
    for key, labels, field in (("styles", STYLES, "jev_style_probs"), ("materials", MATERIALS, "jev_material_probs"),
                               ("colours", COLOURS, "jev_colour_probs")):
        for w, dist in prefs.get(key, []):
            pa = _probs(a, field, labels)
            s += w * math.log(sum(dist.get(l, 0.0) * x for l, x in zip(labels, pa)) + 0.02)
    for w, labs in prefs.get("lab", []):
        L = a.get("lab_mean")
        if L:
            dmin = min(math.dist(L, t) for t in labs)
            s += w * (-(dmin / 28.0) ** 2)
    for w, target, bounds in prefs.get("reach", []):
        base = a.get("mean_srgb") or [0.5, 0.5, 0.5]
        got = apply_tint(base, fit_tint(base, target, bounds))
        s += w * (-(math.dist(srgb2lab(got), srgb2lab(target)) / 25.0) ** 2)
    s += 0.15 * ((a.get("pp_score") or 2) - 2.5)
    return s


def rank(t: str, prefs: dict, size_rng: dict | None = None, exclude=(), seed: int = 0, k: int = 8) -> list:
    cands = []
    for a in pool(t):
        if a["uid"] in exclude:
            continue
        if size_rng:
            dims = {"w": a["size_w_m"], "d": a["size_d_m"], "h": a["size_h_m"]}
            if any(not (lo <= dims[ax] <= hi) for ax, (lo, hi) in size_rng.items()):
                continue
        tie = int(hashlib.md5(f"{seed}:{a['uid']}".encode()).hexdigest()[:6], 16) / 16 ** 6 * 1e-3
        cands.append((asset_score(a, prefs) + tie, a))
    cands.sort(key=lambda x: -x[0])
    return [a for _, a in cands[:k]]


def hex2rgb(h: str) -> tuple:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def rgb2hex(c) -> str:
    return "%02x%02x%02x" % tuple(max(0, min(255, round(x * 255))) for x in c[:3])


def _lin(c):
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


def srgb2lab(c) -> list:
    r, g, b = _lin(c)
    X = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    Y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    Z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    return [116 * f(Y) - 16, 500 * (f(X) - f(Y)), 200 * (f(Y) - f(Z))]


def fit_tint(base_srgb, target_srgb, bounds=((-0.5, 0.5), (0.0, 2.0), (0.3, 1.8))) -> list:
    hb, sb, vb = colorsys.rgb_to_hsv(*_lin(base_srgb))
    ht, st, vt = colorsys.rgb_to_hsv(*_lin(target_srgb))
    dh = ((ht - hb + 0.5) % 1.0) - 0.5 if sb > 0.05 else 0.0
    ss = st / sb if sb > 0.03 else 1.0
    vs = vt / vb if vb > 0.02 else 1.0
    clip = lambda x, lo_hi: max(lo_hi[0], min(lo_hi[1], x))
    return [round(clip(dh, bounds[0]), 4), round(clip(ss, bounds[1]), 4), round(clip(vs, bounds[2]), 4)]


SHELLS = {
    "bedroom": dict(W=4.8, D=4.2, H=2.7, door=(0, 3.6, 0.9), windows=[(3, 1.3, 1.6, 0.75, 1.5)]),
    "children_room": dict(W=4.4, D=4.0, H=2.7, door=(0, 3.2, 0.9), windows=[(2, 0.7, 1.4, 0.8, 1.4)]),
    "living_room": dict(W=6.2, D=5.0, H=2.8, door=(0, 5.0, 0.9),
                        windows=[(3, 1.6, 1.9, 0.6, 1.7), (2, 0.6, 1.4, 0.9, 1.4)]),
    "kitchen": dict(W=4.8, D=4.2, H=2.7, door=(0, 3.6, 0.9), windows=[(2, 1.8, 1.3, 1.1, 1.1)]),
    "bathroom": dict(W=3.6, D=3.0, H=2.6, door=(0, 2.5, 0.8), windows=[(2, 0.4, 0.8, 1.55, 0.7)]),
    "gallery": dict(W=8.4, D=6.4, H=3.4, door=(0, 7.0, 1.0), windows=[(3, 2.6, 1.6, 1.0, 1.9)]),
    "library": dict(W=6.4, D=5.2, H=3.0, door=(0, 5.2, 0.9),
                    windows=[(2, 1.2, 1.3, 0.7, 1.7), (2, 3.9, 1.3, 0.7, 1.7)]),
    "waiting_room": dict(W=6.8, D=5.4, H=2.8, door=(0, 5.6, 1.0),
                         windows=[(3, 1.0, 1.6, 0.7, 1.6), (3, 3.2, 1.6, 0.7, 1.6)]),
}
RENDER_ROOM_TYPE = {"bedroom": "bedroom", "children_room": "bedroom", "living_room": "living", "kitchen": "dining",
                    "bathroom": "bedroom", "gallery": "living", "library": "office", "waiting_room": "living"}


def wall_frame(sh: dict, wall: int):
    W, D = sh["W"], sh["D"]
    return [((0, 0), (1, 0), (0, 1), W), ((W, 0), (0, 1), (-1, 0), D),
            ((W, D), (-1, 0), (0, -1), W), ((0, D), (0, -1), (1, 0), D)][wall]


def on_wall(sh, wall, s, depth, gap=0.01):
    (px, py), (ux, uy), (nx, ny), _ = wall_frame(sh, wall)
    off = depth / 2 + gap
    yaw = math.atan2(nx, -ny)
    return px + ux * s + nx * off, py + uy * s + ny * off, yaw


def openings(sh):
    out = [(sh["door"][0], sh["door"][1], sh["door"][1] + sh["door"][2], 0.0, 2.1, "door")]
    for (w, o, wd, sill, h) in sh["windows"]:
        out.append((w, o, o + wd, sill, sill + h, "window"))
    return out


def corners(o) -> list:
    c, s = math.cos(o["yaw"]), math.sin(o["yaw"])
    hw, hd = o["size"][0] / 2, o["size"][1] / 2
    return [(o["x"] + c * dx - s * dy, o["y"] + s * dx + c * dy) for dx, dy in
            ((-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd))]


def _sat(pa, pb) -> bool:
    for poly in (pa, pb):
        for i in range(4):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % 4]
            ax, ay = y1 - y2, x2 - x1
            a = [ax * x + ay * y for x, y in pa]
            b = [ax * x + ay * y for x, y in pb]
            if max(a) <= min(b) + 1e-6 or max(b) <= min(a) + 1e-6:
                return False
    return True


def overlap(a, b, pad=0.0) -> bool:
    za0, za1 = a.get("z", 0.0), a.get("z", 0.0) + a["size"][2]
    zb0, zb1 = b.get("z", 0.0), b.get("z", 0.0) + b["size"][2]
    if za1 <= zb0 + 1e-4 or zb1 <= za0 + 1e-4:
        return False
    sa = dict(a, size=[max(0.01, a["size"][0] - 2 * pad), max(0.01, a["size"][1] - 2 * pad), a["size"][2]])
    sb = dict(b, size=[max(0.01, b["size"][0] - 2 * pad), max(0.01, b["size"][1] - 2 * pad), b["size"][2]])
    return _sat(corners(sa), corners(sb))


def inside(sh, o, tol=0.005) -> bool:
    return all(-tol <= x <= sh["W"] + tol and -tol <= y <= sh["D"] + tol for x, y in corners(o)) and \
        o.get("z", 0.0) >= -1e-4 and o.get("z", 0.0) + o["size"][2] <= sh["H"] + tol


def keepouts(sh) -> list:
    out = []
    for (w, s0, s1, z0, z1, kind) in openings(sh):
        dep = 1.0 if kind == "door" else 0.35
        x, y, yaw = on_wall(sh, w, (s0 + s1) / 2, dep, 0.0)
        out.append({"id": f"keepout_{kind}_{w}_{s0:.1f}", "x": x, "y": y, "yaw": yaw,
                    "z": 0.0 if kind == "door" else z0,
                    "size": [s1 - s0 + (0.2 if kind == "door" else 0.0), dep, (z1 if kind == "door" else sh["H"] - z0)]})
    return out


def check_scene(sh, objs) -> list:
    bad = []
    ko = keepouts(sh)
    for o in objs:
        if not inside(sh, o):
            bad.append(f"outside:{o['id']}")
        if o.get("layer") in ("skin", "floor", "ceiling") or o.get("ko_ok"):
            continue
        for k in ko:
            if overlap(o, k, 0.01):
                bad.append(f"clearance:{o['id']}:{k['id']}")
    for i, a in enumerate(objs):
        for b in objs[i + 1:]:
            la, lb = a.get("layer"), b.get("layer")
            if la == "floor" or lb == "floor" or la == "ceiling" or lb == "ceiling":
                continue
            if (la == "skin") != (lb == "skin"):
                continue
            if a.get("on") == b["id"] or b.get("on") == a["id"] or a["id"] in b.get("nest", ()) or \
                    b["id"] in a.get("nest", ()):
                continue
            if overlap(a, b, 0.01):
                bad.append(f"overlap:{a['id']}:{b['id']}")
    return bad


class Parts:

    def __init__(self):
        self.parts, self.mats = [], {}

    def mat(self, key, **md):
        self.mats[key] = md
        return key

    def box(self, c, s, m, rz=0.0):
        self.parts.append({"p": "box", "c": [round(v, 4) for v in c], "s": [round(max(v, 0.002), 4) for v in s],
                           "rz": rz, "m": m})

    def rbox(self, c, s, m, r=0.04, rz=0.0, seg=3):
        self.parts.append({"p": "rbox", "c": [round(v, 4) for v in c], "s": [round(max(v, 0.002), 4) for v in s],
                           "rz": rz, "r": round(r, 4), "seg": seg, "m": m})

    def cyl(self, c, r, h, m, ax="z", r2=None, n=20, sm=False):
        self.parts.append({"p": "cyl", "c": [round(v, 4) for v in c], "r": r, "r2": r2, "h": h, "ax": ax, "n": n,
                           "m": m, **({"sm": 1} if sm else {})})

    def sph(self, c, r, m, sc=(1, 1, 1), sm=False):
        self.parts.append({"p": "sph", "c": [round(v, 4) for v in c], "r": r, "sc": list(sc), "m": m,
                           **({"sm": 1} if sm else {})})

    def arch(self, c, r, ri, h, m, n=24):
        self.parts.append({"p": "arch", "c": [round(v, 4) for v in c], "r": r, "ri": ri, "h": h, "n": n, "m": m})

    def bbox(self):
        lo, hi = [1e9] * 3, [-1e9] * 3
        for p in self.parts:
            c = p["c"]
            if p["p"] in ("box", "rbox"):
                cr, sr = abs(math.cos(p.get("rz", 0))), abs(math.sin(p.get("rz", 0)))
                e = [(p["s"][0] * cr + p["s"][1] * sr) / 2, (p["s"][0] * sr + p["s"][1] * cr) / 2, p["s"][2] / 2]
            elif p["p"] == "cyl":
                r = max(p["r"], p["r2"] or 0)
                e = {"z": [r, r, p["h"] / 2], "x": [p["h"] / 2, r, r], "y": [r, p["h"] / 2, r]}[p["ax"]]
            elif p["p"] == "sph":
                e = [p["r"] * s for s in p["sc"]]
            else:
                e = [p["r"], p["h"] / 2, p["r"]]
                c = [c[0], c[1], c[2] + p["r"] / 2]
                e[2] = p["r"] / 2
            for k in range(3):
                lo[k] = min(lo[k], c[k] - e[k])
                hi[k] = max(hi[k], c[k] + e[k])
        return lo, hi

    def to_object(self, oid, typ, x, y, yaw, z=0.0, **kw) -> dict:
        lo, hi = self.bbox()
        sx, sy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
        parts = []
        for p in self.parts:
            q = dict(p)
            q["c"] = [round(p["c"][0] - sx, 4), round(p["c"][1] - sy, 4), round(p["c"][2] - lo[2], 4)]
            parts.append(q)
        proc = {"parts": parts, "mats": self.mats, "bv": 9}
        h = hashlib.sha1(json.dumps(proc, sort_keys=True).encode()).hexdigest()[:20]
        size = [round(hi[0] - lo[0], 4), round(hi[1] - lo[1], 4), round(hi[2] - lo[2], 4)]
        return {"id": oid, "asset": f"ps2:{h}", "type": typ, "x": x, "y": y, "z": z, "yaw": yaw, "size": size,
                "proc": proc, **kw}


REST_TOL = 0.001


def _part_ext(p):
    c = p["c"]
    if p["p"] in ("box", "rbox"):
        cr, sr = abs(math.cos(p.get("rz", 0))), abs(math.sin(p.get("rz", 0)))
        return c, [(p["s"][0] * cr + p["s"][1] * sr) / 2, (p["s"][0] * sr + p["s"][1] * cr) / 2, p["s"][2] / 2]
    if p["p"] == "cyl":
        r = max(p["r"], p["r2"] or 0)
        return c, {"z": [r, r, p["h"] / 2], "x": [p["h"] / 2, r, r], "y": [r, p["h"] / 2, r]}[p["ax"]]
    if p["p"] == "sph":
        return c, [p["r"] * s for s in p["sc"]]
    return [c[0], c[1], c[2] + p["r"] / 2], [p["r"], p["h"] / 2, p["r"] / 2]


def _top_over(p, x0, x1, y0, y1):
    c, e = _part_ext(p)
    if min(x1, c[0] + e[0]) - max(x0, c[0] - e[0]) <= 0.002 or min(y1, c[1] + e[1]) - max(y0, c[1] - e[1]) <= 0.002:
        return None
    qx, qy = min(max(c[0], x0), x1), min(max(c[1], y0), y1)
    if p["p"] == "sph":
        t = 1.0 - ((qx - c[0]) / e[0]) ** 2 - ((qy - c[1]) / e[1]) ** 2
        return c[2] + e[2] * math.sqrt(t) if t > 0 else None
    if p["p"] == "cyl":
        r = max(p["r"], p["r2"] or 0)
        if p["ax"] == "z":
            return c[2] + e[2] if (qx - c[0]) ** 2 + (qy - c[1]) ** 2 < r * r else None
        d = qy - c[1] if p["ax"] == "x" else qx - c[0]
        return c[2] + math.sqrt(r * r - d * d) if abs(d) < r else None
    return c[2] + e[2]


def _base_rect(o, sup):
    if o.get("proc"):
        lo, hi = [1e9, 1e9], [-1e9, -1e9]
        for p in o["proc"]["parts"]:
            c, e = _part_ext(p)
            if c[2] - e[2] <= 0.003:
                lo = [min(lo[0], c[0] - e[0]), min(lo[1], c[1] - e[1])]
                hi = [max(hi[0], c[0] + e[0]), max(hi[1], c[1] + e[1])]
        if lo[0] > hi[0]:
            lo, hi = [-o["size"][0] / 2, -o["size"][1] / 2], [o["size"][0] / 2, o["size"][1] / 2]
    else:
        lo, hi = [-o["size"][0] / 4, -o["size"][1] / 4], [o["size"][0] / 4, o["size"][1] / 4]
    xs, ys = [], []
    co, so = math.cos(o.get("yaw", 0.0)), math.sin(o.get("yaw", 0.0))
    cs, ss = math.cos(sup.get("yaw", 0.0)), math.sin(sup.get("yaw", 0.0))
    for (u, v) in ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])):
        dx, dy = o["x"] + co * u - so * v - sup["x"], o["y"] + so * u + co * v - sup["y"]
        xs.append(cs * dx + ss * dy)
        ys.append(-ss * dx + cs * dy)
    return min(xs), max(xs), min(ys), max(ys)


def rest_z(sup, o):
    z = o.get("z", 0.0)
    if not sup.get("proc"):
        return z
    lz = z - sup.get("z", 0.0)
    x0, x1, y0, y1 = _base_rect(o, sup)
    under = []
    for p in sup["proc"]["parts"]:
        t = _top_over(p, x0, x1, y0, y1)
        if t is not None:
            c, e = _part_ext(p)
            under.append((c[2] - e[2], t))
    free = [t for (_, t) in under if not any(b <= t + REST_TOL and t2 > t + REST_TOL for (b, t2) in under)]
    if not free:
        return z
    best = min(free, key=lambda t: (abs(t - lz), -t))
    if abs(best - lz) <= REST_TOL:
        return z
    return round(sup.get("z", 0.0) + best, 4)
