from __future__ import annotations

import contextlib
import copy
import hashlib
import json
import os
import re
import threading
import time

from . import spec as SP

ENV = "PS2_RENDER_SELECT"
VERSION = "cs1/1"
MARGIN = 0.01
K = 5
PRESET = "preview"
VIEWS = ("cutaway", "eye_A")
ROUTES_ON = ("object", "surface", "light")
IMAGE_CHUNK = 8

_TL = threading.local()
_INSTALL_LOCK = threading.Lock()
_RELAY_SEM: threading.BoundedSemaphore | None = None
_RELAY_SEM_LOCK = threading.Lock()


def active() -> bool:
    return os.environ.get(ENV) == "1"


def route_of(sp: dict) -> str:
    owns = (SP.CLASSES.get(sp.get("cls")) or {}).get("owns") or ()
    if "light" in owns:
        return "light"
    if "window" in owns:
        return "window"
    if "objects" in owns or "style" in owns:
        return "object"
    if "surfaces" in owns:
        return "surface"
    if "colours" in owns:
        return "colour"
    return "arrangement"


def spec_text(sp: dict) -> str:
    look = (sp.get("look") or "").strip()
    if sp.get("voice") is not None:
        return look or (sp.get("label") or "").strip()
    lab = (sp.get("label") or "").strip()
    return f"{lab}: {look}" if look else lab


def light_states() -> list[tuple[str, str, bool]]:
    t0 = SP.TIMES[0]
    return [(f"{t0}_off", t0, False), (f"{t0}_on", t0, True)] + [(t, t, True) for t in SP.TIMES[1:]]


def options(sp: dict, surfaces_fn=None) -> tuple[str, list[dict], str | None]:
    route = route_of(sp)
    if sp.get("neutral"):
        return route, [], "neutral spec"
    if route not in ROUTES_ON:
        return route, [], f"route {route} not selected (measured net <= 0 or not measured)"
    out: list[dict] = []
    if route == "object":
        match = [o.get("query") for o in (sp.get("objects") or []) if o.get("query")]
        if (sp.get("style") or {}).get("query"):
            match.append(sp["style"]["query"])
        if match or any(len(o.get("uids") or []) > 1 for o in sp.get("objects") or []):
            out = [{"kind": "object", "name": f"alt{j}", "j": j, "match": match} for j in range(1, K)]
    elif route == "surface":
        if surfaces_fn is None:
            from . import materials as MT
            surfaces_fn = MT.surfaces
        cls = sp["cls"]
        full = cls in ("floor", "wall_finish")
        use = None if full else SP.CLASSES[cls]["use"]
        text = spec_text(sp)
        ranked = {}
        for fld, sf in (sp.get("surfaces") or {}).items():
            if sf.get("acg") and (use is not None or full):
                hits = [h["acg"] for h in surfaces_fn(text, use, k=K + 1)]
                ranked[fld] = [sf["acg"]] + [a for a in hits if a != sf["acg"]]
        img = any(sf.get("cover") == "image" for sf in (sp.get("surfaces") or {}).values())
        for j in range(1, K):
            acg = {fld: lst[j] for fld, lst in ranked.items() if len(lst) > j}
            if acg or img:
                out.append({"kind": "surface", "name": f"alt{j}", "acg": acg, "ic": j if img else 0})
    elif route == "light" and sp.get("light"):
        L = sp["light"]
        t0 = SP.TIMES[0]
        tm = L.get("time", t0)
        base = (tm, bool(L.get("lamps"))) if tm == t0 else (tm, True)
        out = [{"kind": "light", "name": nm, "time": t, "lamps": lp} for nm, t, lp in light_states() if (t, lp) != base]
    return route, out, None if out else "no option changes the spec"


def apply(plan: dict, picks: list[tuple[str, dict]]) -> tuple[dict, dict]:
    p2 = copy.deepcopy(plan)
    st = {"obj": [], "ic": 0, "n": 0}
    for a, o in picks:
        sp = p2.get(a)
        if not isinstance(sp, dict):
            continue
        if o["kind"] == "object":
            j = int(o["j"])
            for ob in sp.get("objects") or []:
                u = ob.get("uids") or []
                if len(u) > 1:
                    jj = min(j, len(u) - 1)
                    ob["uids"] = [u[jj]] + u[:jj] + u[jj + 1:]
            st["obj"].append((tuple(o.get("match") or ()), j))
        elif o["kind"] == "surface":
            for fld, acg in (o.get("acg") or {}).items():
                sp["surfaces"][fld]["acg"] = acg
            if o.get("ic") and not st["ic"]:
                st["ic"] = int(o["ic"])
        elif o["kind"] == "light":
            sp["light"]["time"], sp["light"]["lamps"] = o["time"], bool(o["lamps"])
    return p2, st


def _rotate(hits: list, j: int, k: int) -> list:
    if len(hits) > 1:
        jj = min(j, len(hits) - 1)
        hits = [hits[jj]] + hits[:jj] + hits[jj + 1:]
    return hits[:max(k, 1)]


def wrap_objects(orig):
    def objects(query, types=None, size_cm=None, k=5, exclude=frozenset()):
        st = getattr(_TL, "state", None)
        if st:
            for match, j in st["obj"]:
                if j and any(m and m in query for m in match):
                    st["n"] += 1
                    return _rotate(orig(query, types=types, size_cm=size_cm, k=k + j, exclude=exclude), j, k)
        return orig(query, types=types, size_cm=size_cm, k=k, exclude=exclude)
    objects.cs1_orig = orig
    return objects


def wrap_cover(orig):
    def retrieve(text, k=5, exclude=frozenset()):
        st = getattr(_TL, "state", None)
        j = st["ic"] if st else 0
        if j:
            st["n"] += 1
            return _rotate(orig(text, k=k + j, exclude=exclude), j, k)
        return orig(text, k=k, exclude=exclude)
    retrieve.cs1_orig = orig
    return retrieve


def install() -> None:
    from . import image_cover as IC, retrieve as RT
    with _INSTALL_LOCK:
        if not hasattr(RT.objects, "cs1_orig"):
            RT.objects = wrap_objects(RT.objects)
        if not hasattr(IC.retrieve, "cs1_orig"):
            IC.retrieve = wrap_cover(IC.retrieve)


@contextlib.contextmanager
def rotation(st: dict | None):
    old = getattr(_TL, "state", None)
    _TL.state = st
    try:
        yield st
    finally:
        _TL.state = old


def _relay_sem() -> threading.BoundedSemaphore:
    global _RELAY_SEM
    with _RELAY_SEM_LOCK:
        if _RELAY_SEM is None:
            from .. import render_client as rc
            try:
                n = rc.gpu_batch_slots()
            except Exception:
                n = 1
            _RELAY_SEM = threading.BoundedSemaphore(max(1, int(n)))
        return _RELAY_SEM


def render_relay(items: list[tuple[str, dict]], name: str) -> tuple[dict, dict]:
    from .. import render_client as rc
    fn = rc.render_many
    info: dict = {}
    with _relay_sem():
        out = fn(items, preset=PRESET, device="gpu", views=VIEWS, name=name, info=info)
    return out, info


def text_features(texts: list[str]):
    from . import _encoder
    return _encoder.encode("clip", texts)


def image_features(paths: list[str]):
    import numpy as np
    from . import _encoder
    parts = [_encoder.encode_images(paths[i:i + IMAGE_CHUNK]) for i in range(0, len(paths), IMAGE_CHUNK)]
    return np.concatenate(parts, axis=0) if parts else np.zeros((0, 768), dtype=np.float32)


def _hash(x) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def _scene_hash(scene: dict) -> str:
    from ...runner.common import scene_hash
    return scene_hash(scene)


class Selector:

    def __init__(self, tag: str, margin: float = MARGIN, render_fn=None, text_fn=None, image_fn=None,
                 surfaces_fn=None, scene_hash_fn=None, install_wrappers: bool = True):
        self.tag = re.sub(r"[^A-Za-z0-9_.-]", "_", str(tag))[:120]
        self.margin = float(margin)
        self.render_fn = render_fn or render_relay
        self.text_fn = text_fn or text_features
        self.image_fn = image_fn or image_features
        self.surfaces_fn = surfaces_fn
        self.scene_hash_fn = scene_hash_fn or _scene_hash
        self.picks: dict[str, dict] = {}
        self.order: list[str] = []
        self.seen: dict[str, str] = {}
        self.log: dict[int, dict] = {}
        if install_wrappers:
            install()

    def _kept(self, skip=()) -> list[tuple[str, dict]]:
        return [(a, self.picks[a]["opt"]) for a in self.order if a in self.picks and a not in skip]

    def realize(self, k: int, plan: dict, realize_fn) -> tuple[dict, float]:
        t_all = time.monotonic()
        log: dict = {"version": VERSION, "round": k, "margin": self.margin}
        self.log[k] = log
        if not (plan and all(SP.is_spec(v) for v in plan.values())):
            log["skip"] = "not an open plan"
            with rotation(None):
                return realize_fn(plan)
        hashes = {a: _hash(sp) for a, sp in plan.items()}
        changed = [a for a in plan if hashes[a] != self.seen.get(a)]
        kept = self._kept(skip=changed)
        log["changed"] = changed
        log["kept"] = {a: o["name"] for a, o in kept}
        base_plan, base_st = apply(plan, kept)
        with rotation(base_st):
            base, base_s = realize_fn(base_plan)
        self.seen = hashes
        for a in changed:
            self.picks.pop(a, None)
        self.order = [a for a in self.order if a in self.picks]
        bh = self.scene_hash_fn(base)
        tm = {"realize_base_s": round(base_s, 3), "realize_alt_s": 0.0, "n_alt_realized": 0}
        log["timings"] = tm
        comps: dict[str, dict] = {}
        log["components"] = comps
        items: list[tuple[str, dict]] = [("base", base)]
        key_of_hash = {bh: "base"}
        t0 = time.monotonic()
        for a in changed:
            sp = plan[a]
            if not isinstance(sp, dict):
                continue
            try:
                route, opts, why = options(sp, self.surfaces_fn)
            except Exception as e:
                route, opts, why = route_of(sp), [], f"options failed: {type(e).__name__}: {e}"[:300]
            c = {"route": route, "text": spec_text(sp), "options": []}
            if why:
                c["none"] = why
            comps[a] = c
            for o in opts:
                p2, st2 = apply(plan, [(a, o)] + kept)
                rec = {"name": o["name"], "opt": o}
                try:
                    with rotation(st2):
                        sc, _ = realize_fn(p2)
                except Exception as e:
                    rec["error"] = f"{type(e).__name__}: {e}"[:300]
                    c["options"].append(rec)
                    continue
                tm["n_alt_realized"] += 1
                h = self.scene_hash_fn(sc)
                rec["n_rot"] = st2["n"]
                rec["scene_hash"] = h[:16]
                if h in key_of_hash:
                    rec["same_as"] = key_of_hash[h]
                    rec["key"] = key_of_hash[h]
                else:
                    key = f"{a}:{o['name']}"
                    key_of_hash[h] = key
                    rec["key"] = key
                    items.append((key, sc))
                c["options"].append(rec)
        tm["realize_alt_s"] = round(time.monotonic() - t0, 3)
        scored = [a for a, c in comps.items() if any("key" in r for r in c["options"])]
        switched: list[str] = []
        if scored:
            try:
                self._score(k, items, comps, scored, tm, log)
                for a in scored:
                    c = comps[a]
                    if c.get("base_score") is None:
                        c["switched"] = False
                        continue
                    best = None
                    for r in c["options"]:
                        if r.get("score") is not None and (best is None or r["score"] > best["score"]):
                            best = r
                    c["best"] = best["name"] if best else None
                    c["gain"] = round(best["score"] - c["base_score"], 5) if best else None
                    c["switched"] = bool(best and best["score"] - c["base_score"] > self.margin)
                    if c["switched"]:
                        self.picks[a] = {"hash": hashes[a], "opt": best["opt"]}
                        switched.append(a)
                        c["pick"] = best["name"]
            except Exception as e:
                log["error"] = f"{type(e).__name__}: {e}"[:500]
                switched = []
                for a in scored:
                    self.picks.pop(a, None)
        else:
            tm.update(n_previews=0, render_s=0.0, clip_s=0.0)
        self.order = [a for a in plan if a in switched] + [a for a in self.order if a not in switched]
        log["switched"] = switched
        scene = base
        if switched:
            t1 = time.monotonic()
            pf, stf = apply(plan, self._kept())
            try:
                with rotation(stf):
                    scene, _ = realize_fn(pf)
            except Exception as e:
                msg = f"combined realize: {type(e).__name__}: {e}"[:500]
                log["combine_error"] = log["error"] = msg
                log["reverted"] = list(switched)
                for a in switched:
                    self.picks.pop(a, None)
                    comps[a]["switched"], comps[a]["reverted"] = False, True
                self.order = [a for a in self.order if a in self.picks]
                switched = []
                log["switched"] = switched
                scene = base
            tm["final_realize_s"] = round(time.monotonic() - t1, 3)
        if switched:
            fh = self.scene_hash_fn(scene)
            log["scene_hash"] = fh[:16]
            if len(switched) == 1:
                a = switched[0]
                want = next(r for r in comps[a]["options"] if r["name"] == comps[a]["pick"])
                log["final_equals_scored"] = fh[:16] == want.get("scene_hash")
        tm["total_s"] = round(time.monotonic() - t_all, 3)
        return scene, base_s

    def _score(self, k, items, comps, scored, tm, log) -> None:
        import numpy as np
        prev = []
        for key, sc in items:
            s2 = copy.deepcopy(sc)
            s2["quality"] = PRESET
            prev.append((key, s2))
        name = f"sel_{self.tag}_r{k}_{time.strftime('%Y%m%d_%H%M%S')}_{len(prev)}"
        t0 = time.monotonic()
        out, info = self.render_fn(prev, name)
        tm["render_s"] = round(time.monotonic() - t0, 3)
        tm["n_previews"] = len(prev)
        log["render"] = {kk: info.get(kk) for kk in ("device", "host", "gpu", "wall_s", "n_items", "n_rendered",
                                                    "failed", "route", "relay_status", "attempts", "server_run")
                         if kk in info}
        t1 = time.monotonic()
        keys = [kk for kk, _ in prev if kk in out and all(v in out[kk] for v in VIEWS)]
        if "base" not in keys:
            raise RuntimeError(f"render: no base preview ({len(keys)} of {len(prev)} previews returned; failed "
                               f"{str(info.get('failed'))[:200]})")
        paths = [out[kk][v] for kk in keys for v in VIEWS]
        txt = np.asarray(self.text_fn([comps[a]["text"] for a in scored]), dtype=np.float32)
        img = np.asarray(self.image_fn(paths), dtype=np.float32).reshape(len(keys), len(VIEWS), -1) if keys else None
        tm["clip_s"] = round(time.monotonic() - t1, 3)
        tm["n_images"] = len(paths)
        row = {kk: i for i, kk in enumerate(keys)}
        for ti, a in enumerate(scored):
            c = comps[a]

            def sc_of(kk):
                if kk not in row:
                    return None, None
                per = [float(img[row[kk], vi] @ txt[ti]) for vi in range(len(VIEWS))]
                return round(sum(per) / len(per), 5), {v: round(per[vi], 5) for vi, v in enumerate(VIEWS)}
            c["base_score"], c["base_views"] = sc_of("base")
            c["base_png"] = out.get("base")
            for r in c["options"]:
                if "key" in r:
                    r["score"], r["views"] = sc_of(r["key"])
                    r["png"] = out.get(r["key"])
