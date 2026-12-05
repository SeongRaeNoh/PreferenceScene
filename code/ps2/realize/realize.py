from __future__ import annotations

import copy
import hashlib
import importlib
import json
import os
import re
from functools import lru_cache

from . import build, core, spec2

W = str(__import__("pathlib").Path(__file__).resolve().parents[3])
SCHEMA_DIR = f"{W}/bench/schema_v2"
ORDER = ["style", "art_style", "palette", "material", "floor", "bath_surface", "wall", "window", "light", "decor", "mood"]
LIGHT_BOUNDS = dict(cct=(2400, 6500), W=(80, 400), win=(0, 400))


@lru_cache(maxsize=1)
def jev() -> dict:
    return json.load(open(os.path.join(core.DATA, "jev_v2.json")))


@lru_cache(maxsize=1)
def style_rank() -> dict:
    p = os.path.join(core.DATA, "style_rank_v5.json")
    return json.load(open(p)) if os.path.exists(p) else {}


SCHEMA_DIRS = {"v2": SCHEMA_DIR, "v3": f"{W}/bench/schema_v3"}
SCHEMA_ALIAS = {"v4": "v3", "v4m": "v3", "v4b": "v3",


                "v4_r1": "v3", "v4m_r1": "v3", "v4b_r1": "v3", "v4_10": "v3", "v4m_10": "v3", "v4b_10": "v3"}


@lru_cache(maxsize=32)
def schema(room: str, ver: str = "v2") -> dict:
    ver = SCHEMA_ALIAS.get(ver, ver)
    return json.load(open(f"{SCHEMA_DIRS[ver]}/{room}.json"))


def top(d: dict | None, default=None):
    return next(iter(d), default) if d else default


class Program:

    def __init__(self, room, plan, seed):
        self.room, self.seed = room, seed
        sch = schema(room)["attributes"]
        bad = [a for a in plan if a not in sch or plan[a] not in sch[a]]
        if bad:
            raise ValueError(f"{room}: unknown attribute or value in plan: {bad}")
        self.v = {a: plan.get(a, vals[0]) for a, vals in sch.items()}
        self.kind = {}
        self.styles, self.mats_dist, self.colours = {"none": 1.0}, {}, {}
        self.style_mats = {}
        self.wood, self.metal, self.uph = "mid", "black", "linen"
        self.flags: dict = {}
        self.decor = dict(n=4, art=1, cats={"vase": 1, "plant": 1}, gallery=False)
        self.decor_add: dict = {}
        self.rug = None
        self.floor = {"material": "acg:WoodFloor051"}
        self.walls = {"material": None, "accent": None, "pat": None, "panels": None}
        self.window = None
        self.light = dict(spec2.LIGHT["warm_ambient"])
        self.mood = dict(spec2.MOOD["serene"], scale=1.0, sat=1.0, val=1.0, cct=None)
        self.pal = dict(spec2.PAL["neutral"])
        self.jev_assets: dict = {}
        J = jev()
        self.fx = {k[3:]: v for k, v in J["global"].items() if k.startswith("fx_")}
        for a in sch:
            kind, vals = spec2.SPEC[room][a]
            self.kind[kind if kind not in self.kind else f"{kind}:{a}"] = (a, self.v[a], vals[self.v[a]])
        for kind in ORDER:
            for key, (a, val, prm) in self.kind.items():
                if key.split(":")[0] == kind:
                    self._apply(kind, a, val, prm, J["values"].get(room, {}).get(a, {}).get(val, {}))
        for key, (a, val, prm) in self.kind.items():
            for slot, _t, _q in spec2.ASSET_Q.get((room, a, val), []):
                self.jev_assets[slot] = J["values"][room][a][val].get(f"asset:{slot}", {})
        self._finish()


        self.srank = {}
        for key in ("style", "art_style"):
            if key in self.kind:
                a, val, _ = self.kind[key]
                for t, rows in style_rank().get(room, {}).get(a, {}).get(val, {}).items():
                    self.srank[t] = ({u: sc for u, sc, _m in rows}, min(sc for _u, sc, _m in rows) - 0.5 if rows else 0.0)

    def style_bonus(self, t, uid):
        d = self.srank.get(t)
        return 0.0 if d is None else d[0].get(uid, d[1])


    def _apply(self, kind, a, val, prm, jv):
        if kind in ("style", "art_style"):
            self.styles = jv.get("styles") or self.styles
            self.style_mats = jv.get("materials") or {}
            self.wood, self.metal = prm.get("wood", self.wood), prm.get("metal", self.metal)
            for c, n in prm.get("decor", {}).items():
                self.decor_add[c] = self.decor_add.get(c, 0) + n
            self.flags.update({k: v for k, v in prm.items() if k not in ("wood", "metal", "decor")})
            if prm.get("rug") and jv.get("rug"):
                self.rug = top(jv["rug"])
        elif kind == "palette":
            self.pal = dict(spec2.PAL[prm])
            self.pal_key = prm
            self.colours = jv.get("colours") or {}
        elif kind == "material":
            self.mats_dist = jv.get("materials") or {}
            self.wood = prm.get("wood", self.wood)
            self.metal = prm.get("metal", self.metal)
            self.uph = prm.get("uph", self.uph)
            self.flags.update({k: v for k, v in prm.items() if k not in ("wood", "metal", "uph")})
            if prm.get("rug"):
                self.flags["big_rug"] = True
        elif kind == "floor":
            self.floor = {"material": top(jv.get("surface"), "acg:WoodFloor051"), "proc": prm.get("proc"),
                          "grid": prm.get("grid", False)}
            if prm.get("rug"):
                self.rug = top(jv.get("rug")) or self.rug or "acg:Carpet002.rect.border-Fabric022"
                self.flags["rugs"] = prm.get("rugs", 1)
                self.flags["floor_rug"] = True
        elif kind == "bath_surface":
            self.walls["material"] = top(jv.get("walls")) if prm.get("walls") else None
            self.walls["accent"] = {"material": top(jv.get("accent"))} if prm.get("accent") else None
            if prm["floor"].get("proc"):
                self.floor = {"material": "acg:Tiles107", "proc": prm["floor"]["proc"]}
            else:
                self.floor = {"material": top(jv.get("floor"), "acg:Tiles107")}
        elif kind == "wall":
            if prm.get("walls"):
                self.walls["material"] = top(jv.get("walls"))
            if prm.get("accent"):
                self.walls["accent"] = dict(prm["accent"])
            if prm.get("walls_pat"):
                self.walls["pat"] = prm["walls_pat"]
            if prm.get("panels"):
                self.walls["panels"] = prm["panels"]
        elif kind == "window":
            self.window = dict(prm, fabric=top(jv.get("fabric")))
        elif kind == "light":
            base = dict(spec2.LIGHT[prm["key"]])
            base.update({k: v for k, v in prm.items() if k != "key"})
            base["hdri"] = top(jv.get("hdri"), "lythwood_room")
            self.light = base
        elif kind == "decor":
            self.decor = dict(prm)
            if prm.get("rug") and jv.get("rug"):
                self.rug = self.rug or top(jv["rug"])
        elif kind == "mood":
            self.mood = dict(spec2.MOOD[prm])
            self.mood_key = prm

    def _finish(self):
        m = self.mood
        self.metal = m.get("metal", self.metal)
        self.wood = m.get("wood", self.wood) if self.kind.get("material") is None else self.wood
        sat = m["sat"] * self.pal.get("sat", 1.0)


        msat = min(1.15, max(0.85, m["sat"]))
        mval = min(1.0, max(0.8, m["val"]))
        self.acc = [build.hsvadj(c, sat=msat, val=1.0) for c in self.pal["acc"]]
        self.tex_sat = sat
        wall = self.pal["wall"]
        if self.flags.get("white"):
            wall = "#f4f4f1"


        self.wall_hex = build.hsvadj(wall, sat=msat, val=mval)
        self.main = self.acc[0]
        self.rug_hex = build.hsvadj(self.pal.get("rug", self.pal["acc"][2]), sat=msat)
        self.curtain_hex = build.hsvadj(self.pal.get("curtain", self.pal["acc"][1]), sat=msat)
        self.wash = list(self.pal.get("wash", [1.0, 1.0]))
        self.surf = self.pal.get("surf")
        if getattr(self, "pal_key", None) == "jewel_gold":
            self.metal = "gold"
        L = self.light
        cct = L["cct"] if m.get("cct") is None else 0.5 * (L["cct"] + m["cct"])
        Wc = L["W"] * m["scale"]
        win = L["win"] * m["scale"] * m.get("win", 1.0)
        lamps = bool(L["lamps"] or (m.get("lamps", False) and not L.get("sheer")))

        fl = core.catalog()["mat_by_id"].get(self.floor["material"], {}).get("mean_srgb", [0.5, 0.5, 0.5])
        rho = 0.5 * (build.lum(core.hex2rgb(self.wall_hex)) + build.lum(fl))
        K = rho * (Wc + win) / max(1e-3, 1 - rho)
        if K > 800:
            f = 800 / K
            Wc, win = Wc * f, win * f
        clip = lambda x, b: max(b[0], min(b[1], x))
        self.lighting = {"ceiling_cct_K": int(clip(cct, LIGHT_BOUNDS["cct"])), "ceiling_W": int(clip(Wc, LIGHT_BOUNDS["W"])),
                         "lamps_on": lamps, "window_W": int(clip(win, LIGHT_BOUNDS["win"])),
                         "window_cct_K": 6000 if cct > 4200 else 5200, "hdri": "ph:" + L["hdri"],
                         "hdri_strength": 0.6 if L.get("sheer") else (0.3 if m["scale"] < 0.6 else 0.45)}
        self.fx_kinds = list(L.get("fx", []))
        add = dict(m.get("add", {}))
        if self.decor.get("bare"):
            self.decor_add, add = {}, {}
        self.decor_cats = dict(self.decor.get("cats", {}))
        for src in (self.decor_add, add):
            for c, n in src.items():
                self.decor_cats[c] = self.decor_cats.get(c, 0) + n
        self.n_decor = 0 if self.decor.get("bare") else self.decor.get("n", 4) + sum(add.values()) + \
            min(2, sum(self.decor_add.values()))


    def wood_mat(self, tone=None):
        return top(jev()["global"][f"wood_{tone or self.wood}"], "acg:Wood049")

    def uph_mat(self, kind=None):
        k = kind or self.uph
        k = k if f"uph_{k}" in jev()["global"] else "linen"
        if k == "plastic":
            k = "cotton"
        return top(jev()["global"][f"uph_{k}"], "acg:Fabric030")

    def lift(self, x):
        return x * 0.2 if self.pal.get("sat", 1.0) >= 1.3 else x

    def textile(self, i=0):
        return self.acc[i % len(self.acc)]

    def prefs(self, t) -> dict:
        p = {"styles": [(1.0, self.styles)]}
        mats = []
        if self.mats_dist:
            mats.append((0.8, self.mats_dist))
        if self.style_mats:
            mats.append((0.4, self.style_mats))
        if mats:
            p["materials"] = mats
        if t in DECOR_T:
            labs = [core.srgb2lab(core.hex2rgb(c)) for c in self.acc]
            p["lab"] = [(0.5, labs)]
        if t in TEXTILE_T:
            k = REACH_ROLE.get(t, 0)
            p["reach"] = [(0.6, core.hex2rgb(self.acc[k]), ((-0.5, 0.5), (0.2, 1.6), (0.55, 1.3)))]
        return p


    def wash_tint(self):
        s, v = self.wash
        return None if (abs(s - 1) < 1e-3 and abs(v - 1) < 1e-3) else [0.0, round(s, 3), round(v, 3)]

    def surf_tint(self, mean_srgb):
        if not self.surf:
            return None
        mode, s, v = self.surf
        dh = 0.0
        if mode == "paint":
            import colorsys
            hb, sb, _ = colorsys.rgb_to_hsv(*core._lin(mean_srgb))
            ht, st, _ = colorsys.rgb_to_hsv(*core._lin(core.hex2rgb(self.wall_hex)))
            dh = ((ht - hb + 0.5) % 1.0) - 0.5 if (sb > 0.05 and st > 0.05) else 0.0
        return [round(dh, 4), round(s, 3), round(v, 3)]

    def floor_tint(self, mid):
        m = core.catalog()["mat_by_id"].get(mid) or {}
        fam = m.get("family", "")
        base = m.get("mean_srgb") or [0.5, 0.5, 0.5]
        if fam in ("WoodFloor", "Wood", "Planks", "WoodSiding", "Cork"):
            return self.wash_tint()
        if fam == "Carpet":
            t = core.fit_tint(base, core.hex2rgb(self.pal.get("carpet", self.rug_hex)), ((-0.5, 0.5), (0.0, 2.0), (0.4, 1.6)))
            return None if t == [0.0, 1.0, 1.0] else t
        if self.surf and self.surf[0] == "wash" and self.surf[1] < 0.3:
            return [0.0, round(self.surf[1], 3), 1.0]
        return None

    def tint_for(self, a, role):
        if role is None:

            if a.get("tint_group") == "wood":
                return self.wash_tint()
            return None
        k = {"textile": 0, "textile2": 1, "textile3": 2, "decor": 0, "decor2": 1, "decor3": 2}[role]
        target = core.hex2rgb(self.acc[k])
        b = a.get("tint_bounds") or [[-0.05, 0.05], [0.7, 1.3], [0.7, 1.25]]
        if role.startswith("textile"):
            b = [[-0.5, 0.5], [0.2, 1.6], [0.55, 1.3]] if a.get("tint_group") in ("textile", "painted", "leather", None) else b
        t = core.fit_tint(a.get("mean_srgb") or [0.5, 0.5, 0.5], target, tuple(tuple(x) for x in b))
        return None if t == [0.0, 1.0, 1.0] else t


DECOR_T = {"vase", "basket", "candle", "tabletop_decor", "sculpture", "tableware", "cookware", "flowers", "toy"}
TEXTILE_T = {"sofa", "armchair", "ottoman", "cushion", "bean_bag", "bench"}
DECOR_T_CH2 = {"plant", "books", "flowers"}
REACH_ROLE = {"sofa": 0, "ottoman": 0, "bean_bag": 0, "armchair": 1, "bench": 1, "cushion": 2}


def compose(room: str, plan: dict, seed: int = 0) -> Program:
    return Program(room, plan, seed)


def room_dict(P: Program) -> dict:
    sh = core.SHELLS[P.room]
    Wd, D, H = sh["W"], sh["D"], sh["H"]
    wall_mat = P.walls["material"] or "acg:ps2paint_" + P.wall_hex.lstrip("#")
    wall = {"material": wall_mat}
    floor = {"material": P.floor["material"]}


    if P.walls["material"]:
        t = P.surf_tint(core.catalog()["mat_by_id"].get(wall_mat, {}).get("mean_srgb") or [0.5, 0.5, 0.5])
        if t:
            wall["hsv_tint"] = t
    ft = P.floor_tint(P.floor["material"])
    if ft:
        floor["hsv_tint"] = ft
    return {"room_type": core.RENDER_ROOM_TYPE[P.room], "polygon": [[0, 0], [Wd, 0], [Wd, D], [0, D]], "height": H,
            "doors": [{"wall": sh["door"][0], "offset": sh["door"][1], "width": sh["door"][2], "height": 2.1,
                       "swing": "none"}],
            "windows": [{"wall": w, "offset": o, "width": wd, "sill": s, "height": h} for (w, o, wd, s, h) in sh["windows"]],
            "wall": wall, "floor": floor, "rug": None}


def realize(room_type: str, plan: dict, seed: int = 0, scene_id: str | None = None, quality: str = "final",
            schema_version: str | None = None, render_protocol: str = "current", proc_choices: dict | None = None,
            proc_slots: list | None = None) -> dict:
    ver = schema_version or os.environ.get("PS2_SCHEMA", "v2")
    ver = SCHEMA_ALIAS.get(ver, ver)
    if ver == "v3":
        return realize3(room_type, plan, seed, scene_id, quality, render_protocol, proc_choices, proc_slots)
    if proc_choices is not None or proc_slots is not None:
        raise ValueError("proc_choices exist only for schema v3 (realize3)")
    if render_protocol != "current":
        raise ValueError("render_protocol 'split' exists only for schema v3 (realize3)")
    from . import rooms
    P = compose(room_type, plan, seed)
    R = build.Room(P)
    room = room_dict(P)
    rooms.BUILDERS[room_type](R)
    rooms.finish(R, room)
    bad = core.check_scene(R.sh, R.objs)
    sid = scene_id or f"{room_type}_{hashlib.sha1(json.dumps(P.v, sort_keys=True).encode()).hexdigest()[:8]}_s{seed}"


    L = P.lighting
    wb_K = 0.7 * L["ceiling_cct_K"] + 0.3 * L["window_cct_K"]


    post = {"wb_K": int(round(wb_K, -1)), "wb_alpha": 0.5 if room_type == "gallery" else 1.0}
    return {"format": "r2u-scene/0", "quality": quality, "room": room, "objects": R.objs, "lighting": P.lighting,
            "post": post, "views": ["cutaway", "eye_A"],
            "meta": {"scene_id": sid, "room_type": room_type, "plan": P.v, "seed": seed, "violations": bad,
                     "dropped": R.dropped, "n_objects": len(R.objs), "realizer": "ps2-realize/2",
                     "eye_clear": getattr(R, "eye_log", [])}}


def operators(room: str, attr: str, value: str) -> dict:
    from . import rooms
    kind, vals = spec2.SPEC[room][attr]
    prm = vals[value]
    jv = jev()["values"].get(room, {}).get(attr, {}).get(value, {})
    o: dict = {}
    top3 = lambda d: ", ".join(f"{k.replace('acg:', '')} {v:.2f}" for k, v in list((d or {}).items())[:3])
    if kind in ("style", "art_style"):
        o["asset style prior (JEV)"] = top3(jv.get("styles"))
        o["asset material prior (JEV)"] = top3(jv.get("materials"))
        o["furniture wood"] = prm['wood'] + " (" + str(top(jev()['global']['wood_' + prm['wood']])) + ")"
        o["metal finish"] = prm["metal"]
        if prm.get("decor"):
            o["added decor"] = prm["decor"]
        if jv.get("rug") and prm.get("rug"):
            o["rug"] = top(jv["rug"])
    elif kind == "palette":
        p = spec2.PAL[prm]
        o["wall paint"] = p["wall"]
        o["accents (textiles, decor, art)"] = p["acc"]
        o["textile saturation"] = p["sat"]
        o["decor colour prior (JEV)"] = top3(jv.get("colours"))
    elif kind == "material":
        o["asset material prior (JEV)"] = top3(jv.get("materials"))
        o.update({k: v for k, v in prm.items()})
    elif kind in ("floor", "counter", "backsplash"):
        if jv.get("surface"):
            o["material (JEV top-3)"] = top3(jv["surface"])
        o.update({k: v for k, v in prm.items() if k not in ("fam", "q")})
        if jv.get("rug"):
            o["rug"] = top(jv["rug"])
    elif kind in ("wall", "bath_surface"):
        for k in ("walls", "accent", "floor"):
            if jv.get(k):
                o[f"{k} material (JEV top-3)"] = top3(jv[k])
        o.update({k: v for k, v in prm.items() if k not in ("walls", "accent", "floor")})
        if isinstance(prm.get("accent"), dict) and prm["accent"].get("pat"):
            o["accent wall 2"] = f"pattern {prm['accent']['pat']} in palette colours"
        if kind == "bath_surface" and prm["floor"].get("proc"):
            o["floor"] = "procedural herringbone tiles"
    elif kind == "light":
        L = dict(spec2.LIGHT[prm["key"]], **{k: v for k, v in prm.items() if k != "key"})
        o["ceiling"] = f"{L['cct']} K, {L['W']} W"
        o["window"] = f"{L['win']} W"
        o["lamps on"] = L["lamps"]
        o["fixtures"] = L["fx"]
        o["HDRI (JEV)"] = top3(jv.get("hdri"))
    elif kind == "decor":
        o.update(prm)
        if jv.get("rug"):
            o["rug"] = top(jv["rug"])
    elif kind == "mood":
        o.update(spec2.MOOD[prm])
        o["note"] = "cct blended 50/50 with the lighting value; scale multiplies light power; sat and val change textiles and wall paint"
    elif kind == "window":
        o["treatment"] = prm["kind"]
        if jv.get("fabric"):
            o["fabric (JEV)"] = top3(jv["fabric"])
    else:
        o.update(prm)
    if (room, attr) in rooms.OPS:
        o["builder"] = rooms.OPS[(room, attr)].get(value, "")
    for slot, t, q in spec2.ASSET_Q.get((room, attr, value), []):
        d = jv.get(f"asset:{slot}", {})
        A = {a["uid"]: a for a in core.pool(t)}
        o[f"{slot} asset (JEV top-2)"] = "; ".join(f"{k[:8]} '{(A.get(k, {}).get('description_clean') or '')[:40]}' {v:.2f}"
                                                  for k, v in list(d.items())[:2])
    return o


TEXTILE_B3 = ((-0.5, 0.5), (0.0, 2.0), (0.3, 2.0))


def is_open(x) -> bool:
    from .open import spec as OS
    return OS.is_spec(x)


def value_ok(x, vals) -> bool:
    if not isinstance(x, dict):
        return x in vals
    from .open import spec as OS
    try:
        OS.validate(x)
    except OS.SpecError:
        return False
    return True


class Program3(Program):

    def __init__(self, room, plan, seed):
        from . import spec3
        self.ver = "v3"
        self.room, self.seed = room, seed
        if room not in spec3.SPEC:
            raise NotImplementedError(f"schema v3 realization exists only for {sorted(spec3.SPEC)} (phase A)")
        sch = schema(room, "v3")["attributes"]
        S = spec3.SPEC[room]
        bad = [a for a in plan if a not in sch or not value_ok(plan[a], sch[a])]
        if bad:
            raise ValueError(f"{room}: unknown v3 attribute or value in plan: {bad}")


        self.v, self.vb, self.open, prm = {}, {}, {}, {}
        for a, vals in sch.items():
            x = plan.get(a, vals[0])
            if isinstance(x, dict):
                raise ValueError(f"{room}.{a}: Program3 takes schema labels only; a plan of open specs goes to the open path")
            self.v[a] = self.vb[a] = x
            prm[a] = S[a][1][x]
        alias, J = spec3.JEV_ALIAS.get(room, {}), jev()

        def jv(a, val):
            a2, v2 = alias.get((a, val), (a, val))
            return J["values"].get(room, {}).get(a2, {}).get(v2, {})

        self.kind = {}
        for a in sch:
            kind, vals = S[a]
            self.kind[kind] = (a, self.vb[a], prm[a])

        for kind, (name, prm) in spec3.ROOM_FIXED.get(room, {}).items():
            self.kind.setdefault(kind, (None, name, prm))
        self.feature_wall_idx = spec3.FEATURE_WALL_IDX.get(room, 2)
        self.flags, self.decor_add, self.rug, self.mats_dist, self.colours = {}, {}, None, {}, {}
        self.walls = {"material": None, "accent": None, "pat": None, "panels": None}
        self.mood = dict(cct=None, scale=1.0, sat=1.0, val=1.0, add={})
        self.fx = {k[3:]: v for k, v in J["global"].items() if k.startswith("fx_")}
        _, val, k = self.kind["fstyle"]
        self.kit = dict(k, name=val)
        self.styles, self.style_mats = dict(k["styles"]), dict(k["materials"])
        self.metal, self.wood = k["metal"], "kit"
        if k["kit"] == "rattan":
            self.flags["boho"] = True
        u = self.kind["uphol"][2]
        self.uph, self.uph_pref = u["kind"], dict(u["pref"])
        self.pal = dict(wall=self.kind["wallcol"][2], acc=[u["col"], u["col"], u["pillow"]], rug="#8a2b2b",
                        curtain=spec3.FIXED["curtain_default"], wash=[1.0, 1.0], surf=None,
                        carpet=self.kind["floor3"][2].get("carpet", "#cdc2ae"), sat=1.0)


        self.feature = self.kind["fwall"][2]
        a, val, prm = self.kind["floor3"]
        self.floor = {"material": prm.get("surface") or top(jv(a, val).get("surface"), "acg:WoodFloor051"),
                      "proc": prm.get("proc"), "grid": False, "weave3": bool(prm.get("weave3"))}
        self.big_rug = bool(prm.get("big_rug"))
        self.big_tiles = bool(prm.get("tiles"))
        a, val, prm = self.kind["window3"]
        self.window = dict(prm, fabric=top(jv(a, val).get("fabric")))
        a, val, prm = self.kind["light3"]
        self.light = dict(prm, hdri=prm.get("hdri") or top(jv(a, val).get("hdri"), "lythwood_room"))
        self.decor = dict(self.kind["decor3"][2])


        self.jev_assets = {}

        self.acc = list(self.pal["acc"])
        self.tex_sat, self.wall_hex, self.main = 1.0, self.pal["wall"], self.acc[0]
        self.rug_hex, self.curtain_hex = self.pal["rug"], self.pal["curtain"]
        self.wash, self.surf = [1.0, 1.0], None
        L = self.light
        self.lighting = {"ceiling_cct_K": int(L["cct"]), "ceiling_W": int(L["W"]), "lamps_on": bool(L["lamps"]),
                         "window_W": int(L["win"]), "window_cct_K": int(L["wcct"]), "hdri": "ph:" + L["hdri"],
                         "hdri_strength": float(L["hdri_s"])}
        self.fx_kinds = list(L["fx"])
        self.decor_cats = dict(self.decor.get("cats", {}))
        self.n_decor = int(self.decor.get("n", 0))
        self.exposure_ev = float(spec3.EXPOSURE.get(room, 0.0) + L.get("ev", 0.0))
        self.srank = {}
        a, val, _ = self.kind["fstyle"]
        a2, v2 = alias.get((a, val), (None, None))
        for t, rows in (style_rank().get(room, {}).get(a2, {}).get(v2, {}).items() if a2 else []):
            self.srank[t] = ({u_: sc for u_, sc, _m in rows}, min(sc for _u, sc, _m in rows) - 0.5 if rows else 0.0)

    def tint_for(self, a, role):
        if role is None or not role.startswith("textile"):
            return Program.tint_for(self, a, role)
        k = {"textile": 0, "textile2": 1, "textile3": 2}[role]
        t = core.fit_tint(a.get("mean_srgb") or [0.5, 0.5, 0.5], core.hex2rgb(self.acc[k]), TEXTILE_B3)
        return None if t == [0.0, 1.0, 1.0] else t

    def wood_mat(self, tone=None):
        if tone in (None, "kit"):
            return self.kit["wood"]
        return {"light": "acg:Wood050", "mid": "acg:Wood049", "dark": "acg:Wood051"}.get(tone, self.kit["wood"])

    def prefs(self, t) -> dict:
        from . import spec3
        p = {"styles": [(1.0, self.styles)], "materials": [(0.4, self.style_mats)]}
        if t in TEXTILE_T:
            p["materials"].append((0.8, self.uph_pref))
            k = REACH_ROLE.get(t, 0)
            p["reach"] = [(3.0, core.hex2rgb(self.acc[k]), TEXTILE_B3)]
        if t in DECOR_T:
            p["lab"] = [(0.5, [core.srgb2lab(core.hex2rgb(c)) for c in spec3.FIXED["decor"]])]
        dp = self.decor.get("prefs") if self.decor.get("param") else None
        if dp and (t in DECOR_T or t in DECOR_T_CH2):


            p["styles"].append((1.0, dp["styles"]))
            p["materials"].append((0.8, dp["materials"]))
            p["colours"] = [(0.8, dp["colours"])]
            if dp.get("hex"):
                p["lab"] = [(0.5, [core.srgb2lab(core.hex2rgb(dp["hex"]))])]
        return p


RENDER_PROTOCOLS = ("current", "split")
CAM_UNIFIED_ENV = "PS2_CAM_UNIFIED"
CAM_UNIFIED_VERSION = "t2s-cam/1"
CAM_CONTENT_KEYS = ("lamp_cct_K", "lamp_scale")


def neutral_cutaway(room_type: str, objs: list) -> dict:
    from . import spec3
    N = spec3.CUTAWAY_NEUTRAL
    lighting = {"ceiling_cct_K": int(N["cct"]), "ceiling_W": int(N["W"]), "lamps_on": False, "window_W": int(N["win"]),
                "window_cct_K": int(N["wcct"]), "hdri": "ph:" + N["hdri"], "hdri_strength": float(N["hdri_s"])}
    post = {"wb_K": int(round(0.7 * N["cct"] + 0.3 * N["wcct"], -1)), "wb_alpha": spec3.WB_ALPHA, "wb_mode": "noclip",
            "exposure_ev": round(float(spec3.EXPOSURE.get(room_type, 0.0) + N.get("ev", 0.0)), 3),
            "wb_keep_bg": True}
    ov = {}
    for o in objs:
        pr = o.get("proc")
        if not isinstance(pr, dict) or not any(float((m or {}).get("emit") or 0) > 0 for m in (pr.get("mats") or {}).values()):
            continue
        pr2 = json.loads(json.dumps(pr))
        for m in pr2["mats"].values():
            if m and m.get("emit"):
                m.pop("emit", None)
                m.pop("emit_rgb", None)
        h = hashlib.sha1(json.dumps(pr2, sort_keys=True).encode()).hexdigest()[:20]
        ov[str(o["id"])] = {"asset": f"ps2:{h}", "proc": pr2}
    return {"lighting": lighting, "post": post, "objects": ov}


def load_room3(room_type: str) -> None:
    from . import living3
    if room_type in living3.BUILDERS3:
        return
    name = f"{__package__}.{room_type}3"
    try:
        importlib.import_module(name)
    except ModuleNotFoundError as e:
        if e.name != name:
            raise


def _cct_lin(K: float) -> list:
    import math
    t = K / 100.0
    r = 255.0 if t <= 66 else 329.698727446 * (t - 60) ** -0.1332047592
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * (t - 60) ** -0.0755148492
    b = 255.0 if t >= 66 else (0.0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    c = [min(1.0, max(1e-3, v / 255.0)) for v in (r, g, b)]
    c = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return [v / max(c) for v in c]


def realize3(room_type: str, plan: dict, seed: int = 0, scene_id: str | None = None, quality: str = "final",
             render_protocol: str = "current", proc_choices: dict | None = None, proc_slots: list | None = None) -> dict:
    from . import spec3
    if render_protocol not in RENDER_PROTOCOLS:
        raise ValueError(f"render_protocol must be one of {RENDER_PROTOCOLS}")
    from .open import build as open_build
    open_tr = None
    if open_build.is_open_plan(plan):
        from .open import rooms as open_rooms
        open_rooms.ensure(room_type)
        P = open_build.ProgramOpen(room_type, plan, seed)
        R = build.Room(P, rest=True)
        room = room_dict(P)
        open_tr = open_build.build_room(R, room)
        pl = None
        hv = plan
    else:
        from . import bedroom3, living3
        load_room3(room_type)
        P = Program3(room_type, plan, seed)
        R = build.Room(P, rest=True)
        room = room_dict(P)
        living3.BUILDERS3[room_type](R)
        living3.finish3(R, room)
        if getattr(R, "post3", None):
            R.post3(R, room)


        from .proclib import api as proclib_api
        pl = proclib_api.apply(R, room_type, P, proc_choices, slots_out=proc_slots)
        hv = P.v
    bad = core.check_scene(R.sh, R.objs)
    sid = scene_id or f"{room_type}_v3_{hashlib.sha1(json.dumps(hv, sort_keys=True).encode()).hexdigest()[:8]}_s{seed}"
    L = P.lighting


    wb_K = 0.7 * L["ceiling_cct_K"] + 0.3 * L["window_cct_K"]
    if L["window_W"] == 0:


        wb_K = L["ceiling_cct_K"]
    post = {"wb_K": int(round(wb_K, -1)), "wb_alpha": spec3.WB_ALPHA, "wb_mode": "noclip",
            "exposure_ev": round(P.exposure_ev, 3)}
    if spec3.WB_MODE == "camera":


        r = float(P.light.get("wb_r", spec3.WB_RESIDUAL))
        mired = (1.0 - r) * 1e6 / wb_K + r * 1e6 / 6500.0
        post = {"wb_cam_K": int(round(1e6 / mired, -1)), "exposure_ev": round(P.exposure_ev, 3)}
        if P.light.get("backdrop"):


            c, c0 = _cct_lin(1e6 / mired), _cct_lin(6500.0)
            g = [c0[i] / c[i] for i in range(3)]
            y = 0.2126 * g[0] + 0.7152 * g[1] + 0.0722 * g[2]
            post["backdrop_rgb"] = [round(float(P.light["backdrop"][i]) * y / g[i], 5) for i in range(3)]
    if P.light.get("backdrop") and "backdrop_rgb" not in post:
        post["backdrop_rgb"] = list(P.light["backdrop"])
    for k in ("lamp_cct_K", "lamp_scale"):
        if P.light.get(k):
            post[k] = P.light[k]
    cam = None
    if open_tr is not None and os.environ.get(CAM_UNIFIED_ENV) == "1":


        if render_protocol == "split":
            raise ValueError(f"{CAM_UNIFIED_ENV}=1: render protocol 'split' carries its own camera post (not handled)")
        post = {k: post[k] for k in CAM_CONTENT_KEYS if k in post}
        cam = CAM_UNIFIED_VERSION
    sc = {"format": "r2u-scene/0", "quality": quality, "room": room, "objects": R.objs, "lighting": P.lighting,
          "post": post, "views": ["cutaway", "eye_A"],
          "meta": {"scene_id": sid, "room_type": room_type, "plan": P.v, "seed": seed, "violations": bad,
                   "dropped": R.dropped, "n_objects": len(R.objs), "realizer": "ps2-realize/3", "schema": "v3",
                   "eye_clear": getattr(R, "eye_log", [])}}
    if cam is not None:
        sc["meta"]["camera"] = cam
    if pl is not None:
        sc["meta"]["proclib"] = pl
    if open_tr is not None:
        sc["meta"]["open"] = open_tr
    if getattr(R, "meta3", None) is not None:
        sc["meta"]["layout3"] = R.meta3
    if render_protocol == "split":
        nc = neutral_cutaway(room_type, R.objs)


        same = (not nc["objects"] and nc["lighting"] == P.lighting and post.get("exposure_ev", 0.0) >= 0 and
                {k: v for k, v in nc["post"].items() if k != "wb_keep_bg"} == post)
        if not same:
            sc["view_override"] = {"cutaway": nc}
            sc["meta"]["render_protocol"] = "split"
    return sc
