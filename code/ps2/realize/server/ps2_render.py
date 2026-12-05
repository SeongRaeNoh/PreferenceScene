from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import subprocess
import sys
import threading
import time
import zlib
from concurrent.futures import ThreadPoolExecutor

REPO = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
S = os.environ.get("PS2_RENDER_LIBS", os.path.join(REPO, "render_libs"))
R = os.environ.setdefault("PREFSCENE_ROOT", os.path.join(REPO, "data"))
PS2 = os.environ.get("PS2_ROOT", os.path.join(R, "render_work"))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, S)

import r2u_render
from facet.render import service as fsvc
from facet.render.catalog import AssetCatalog, AssetRecord, MaterialRecord
from facet.render.geometry import hide_planes
from facet.render.plan import Plan, plan_key
from types import MappingProxyType
from facet.core import schema as fschema


LIGHT_BOUNDS_F1L = dict(fschema.LIGHT_BOUNDS, ceiling_W=(0.0, 400.0), window_cct_K=(2000.0, 6500.0),
                        hdri_strength=(0.0, 0.6))
fschema.LIGHT_BOUNDS = MappingProxyType(LIGHT_BOUNDS_F1L)

PROC_DIR = f"{PS2}/assets/proc"
PROC_TABLE = f"{PROC_DIR}/proc_table.jsonl"
PAINT_DIR = f"{PS2}/assets/paint"
BLENDER = os.environ.get("PS2_BLENDER", "blender")
WORKER = os.path.join(HERE, "blender", "worker_cpu.py")
WORKER_GPU = os.path.join(HERE, "blender", "worker_gpu.py")
ALLOWED_GPUS = {int(g) for g in os.environ.get("PS2_RENDER_ALLOWED_GPUS", "0,1,2,3,4,5,6,7").split(",") if g.strip()}
PRESETS = {"preview": {"width": 768, "height": 576, "samples": 64}}
PAINT_BASE = os.environ.get("PS2_PAINT_BASE", "acg:PaintedPlaster017")
PAINT_PREFIX = "acg:ps2paint_"
RENDER_ROOM_TYPE = {"living", "bedroom", "dining", "office"}


def load_proc_table() -> dict:
    out = {}
    if os.path.exists(PROC_TABLE):
        for line in open(PROC_TABLE):
            if line.strip():
                r = json.loads(line)
                out[r["uid"]] = r
    return out


def build_proc_assets(scenes: list[dict]) -> dict:
    have = load_proc_table()
    need = {}
    for sc in scenes:
        for o in sc.get("objects", []):
            if str(o["asset"]).startswith("ps2:") and o["asset"] not in have and o["asset"] not in need:
                if "proc" not in o:
                    raise ValueError(f"object {o['id']}: procedural asset {o['asset']} has no 'proc' parts")
                need[o["asset"]] = {"uid": o["asset"], "type": o.get("type", "proc"), "proc": o["proc"]}
    if not need:
        return {"built": 0, "s": 0.0}
    os.makedirs(PROC_DIR, exist_ok=True)
    spec_path = os.path.join(PROC_DIR, f"_build_{os.getpid()}_{int(time.time())}.json")
    json.dump(list(need.values()), open(spec_path, "w"))
    t0 = time.time()
    log = open(os.path.join(PROC_DIR, "build.log"), "ab")
    env = dict(os.environ, CUDA_VISIBLE_DEVICES="-1")
    r = subprocess.run([BLENDER, "-b", "-t", "8", "--factory-startup", "-noaudio", "--python-exit-code", "1", "--python",
                        os.path.join(HERE, "blender", "build_proc.py"), "--", "--specs", spec_path,
                        "--out", PROC_DIR, "--acg-root", f"{R}/assets/materials/ambientcg"],
                       stdout=log, stderr=subprocess.STDOUT, env=env)
    log.close()
    if r.returncode != 0:
        raise RuntimeError(f"build_proc.py failed (exit {r.returncode}); see {PROC_DIR}/build.log")
    os.remove(spec_path)
    have = load_proc_table()
    missing = [u for u in need if u not in have]
    if missing:
        raise RuntimeError(f"build_proc.py did not produce {missing[:5]}")
    return {"built": len(need), "s": round(time.time() - t0, 2)}


def _png_rgb(path: str, rgb: tuple[int, int, int], n: int = 8) -> None:
    raw = b"".join(b"\x00" + bytes(rgb) * n for _ in range(n))
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    tmp = path + f".tmp{os.getpid()}"
    open(tmp, "wb").write(png)
    os.replace(tmp, path)


def paint_ids(scenes: list[dict]) -> set[str]:
    ids = set()
    for sc in scenes:
        rm = sc["room"]
        for k in ("wall", "floor", "rug"):
            if rm.get(k) and str(rm[k].get("material", "")).startswith(PAINT_PREFIX):
                ids.add(rm[k]["material"])
    return ids


def ensure_paints(ids: set[str]) -> None:
    os.makedirs(PAINT_DIR, exist_ok=True)
    for mid in ids:
        hx = mid[len(PAINT_PREFIX):]
        p = os.path.join(PAINT_DIR, f"{hx}.png")
        if not os.path.exists(p):
            _png_rgb(p, tuple(int(hx[i:i + 2], 16) for i in (0, 2, 4)))


class PS2Catalog(AssetCatalog):
    def _read_assets(self):
        out = super()._read_assets()
        for uid, r in load_proc_table().items():
            out[uid] = AssetRecord(uid, os.path.join(PROC_DIR, r["glb"]), 0.0, 1.0, (0.0, 0.0, 0.0),
                                   tuple(float(x) for x in r["size"]), r.get("type", "proc"))
        return out

    def _read_materials(self):
        out = super()._read_materials()
        base = out[PAINT_BASE]
        if os.path.isdir(PAINT_DIR):
            for f in os.listdir(PAINT_DIR):
                if f.endswith(".png") and len(f) == 10:
                    hx = f[:6]
                    maps = {"Color": os.path.join(PAINT_DIR, f)}
                    for k in ("Roughness", "NormalGL"):
                        if k in base.maps:
                            maps[k] = base.maps[k]
                    srgb = tuple(int(hx[i:i + 2], 16) / 255 for i in (0, 2, 4))
                    out[f"{PAINT_PREFIX}{hx}"] = MaterialRecord(f"{PAINT_PREFIX}{hx}", maps, base.size_m, "Paint", srgb)
        return out


def r2u_asset_info_extend() -> None:
    info = r2u_render.asset_info()
    for uid, r in load_proc_table().items():
        info[uid] = {"type": r.get("type", "proc"), "placement": "floor", "size": list(r["size"])}


class PS2Service(fsvc.RenderService):

    hide_requests: dict = {}
    look_requests: dict = {}
    _hlock = threading.Lock()

    def plan(self, spec, layout, views, quality, out_dir=None, save_blend=False):
        pl = super().plan(spec, layout, views, quality, out_dir, save_blend)
        with self._hlock:
            req = dict(self.hide_requests.get(spec.spec_hash(), {}))
            look = dict(self.look_requests.get(spec.spec_hash(), {}))
        if not req and not look:
            return pl
        data = dict(pl.data)
        if req:
            planes = hide_planes(spec.room.shell)
            objs = []
            for o in data["objects"]:
                g = req.get(o["eid"])
                if g is not None and g in planes:
                    o = {**o, "hide_plane": list(planes[g])}
                objs.append(o)
            data["objects"] = objs
        if look.get("backdrop_rgb"):
            data["world"] = dict(data["world"], backdrop_rgb=[float(c) for c in look["backdrop_rgb"]])
        if look.get("exposure_ev"):
            lk = dict(data["look"])
            lk["exposure"] = float(lk.get("exposure", 0.0)) + float(look["exposure_ev"])
            data["look"] = lk
        if look.get("wb_temperature"):
            data["look"] = dict(data["look"], wb_temperature=float(look["wb_temperature"]),
                                wb_tint=float(look.get("wb_tint") or 0.0))
        if look.get("lamp_cct_K") or look.get("lamp_scale"):
            objs = []
            for o in data["objects"]:
                lp = o.get("lamp")
                if lp:
                    lp = dict(lp)
                    if look.get("lamp_cct_K"):
                        lp["cct_K"] = float(look["lamp_cct_K"])
                    if look.get("lamp_scale"):
                        lp["watts"] = float(lp["watts"]) * float(look["lamp_scale"])
                    o = {**o, "lamp": lp}
                objs.append(o)
            data["objects"] = objs
        data["render_key"] = None
        data["render_key"] = plan_key({k: v for k, v in data.items()})
        return Plan(data, pl.warnings)


def _cct_rgb_lin(K: float):
    import math
    t = K / 100.0
    r = 255.0 if t <= 66 else 329.698727446 * (t - 60) ** -0.1332047592
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * (t - 60) ** -0.0755148492
    b = 255.0 if t >= 66 else (0.0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    c = [min(1.0, max(1e-3, v / 255.0)) for v in (r, g, b)]
    c = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    m = max(c)
    return [v / m for v in c]


def white_balance(png: str, K: float, alpha: float, index_png: str | None = None, wall_hex: str | None = None) -> None:
    import numpy as np
    from PIL import Image
    im = Image.open(png)
    mode = im.mode
    a = np.asarray(im.convert("RGBA" if "A" in mode else "RGB")).astype(np.float32) / 255.0
    rgb = a[..., :3]
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    w = np.array(_cct_rgb_lin(K), np.float32)
    ix = None
    if index_png and os.path.exists(index_png):
        ix = np.asarray(Image.open(index_png))
        if ix.ndim == 3:
            ix = ix[..., 0]
        if ix.shape != rgb.shape[:2]:
            ix = None
    if wall_hex and ix is not None and int((ix == 1).sum()) > 4000:


        obs = lin[ix == 1].mean(axis=0) + 1e-4
        exp = np.array([int(wall_hex[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)
        exp = np.where(exp <= 0.04045, exp / 12.92, ((exp + 0.055) / 1.055) ** 2.4)
        r_obs, r_exp = obs / obs.mean(), exp / max(float(exp.mean()), 1e-4)
        w = np.clip(r_obs / np.maximum(r_exp, 1e-3), 0.3, 3.0)
    g = (1.0 / w) ** alpha
    g = g / float(0.2126 * g[0] + 0.7152 * g[1] + 0.0722 * g[2])
    lin = np.clip(lin * g, 0.0, 1.0)
    out = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
    if ix is not None:
        keep = ((ix == 0) & (rgb.min(axis=-1) >= 0.98))[..., None]

        out = np.where(keep, rgb, out)
    a[..., :3] = out
    Image.fromarray((a * 255.0 + 0.5).astype(np.uint8)).save(png)


def white_balance_noclip(png: str, K: float, alpha: float, index_png: str | None = None,
                         wall_hex: str | None = None, keep_bg: bool = False) -> None:
    import numpy as np
    from PIL import Image
    im = Image.open(png)
    mode = im.mode
    a = np.asarray(im.convert("RGBA" if "A" in mode else "RGB")).astype(np.float32) / 255.0
    rgb = a[..., :3]
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    w = np.array(_cct_rgb_lin(K), np.float32)
    ix = None
    if index_png and os.path.exists(index_png):
        ix = np.asarray(Image.open(index_png))
        if ix.ndim == 3:
            ix = ix[..., 0]
        if ix.shape != rgb.shape[:2]:
            ix = None
    if wall_hex and ix is not None and int((ix == 1).sum()) > 4000:
        obs = lin[ix == 1].mean(axis=0) + 1e-4
        exp = np.array([int(wall_hex[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)
        exp = np.where(exp <= 0.04045, exp / 12.92, ((exp + 0.055) / 1.055) ** 2.4)
        r_obs, r_exp = obs / obs.mean(), exp / max(float(exp.mean()), 1e-4)
        w = np.clip(r_obs / np.maximum(r_exp, 1e-3), 0.3, 3.0)
    g = (1.0 / w) ** alpha
    g = g / float(g.max())
    k = 1.0 / float(0.2126 * g[0] + 0.7152 * g[1] + 0.0722 * g[2])
    y = lin * (g * k)
    m = y.max(axis=-1, keepdims=True)
    y = np.where(m > 1.0, y / np.maximum(m, 1e-6), y)
    out = np.where(y <= 0.0031308, y * 12.92, 1.055 * np.maximum(y, 0.0) ** (1 / 2.4) - 0.055)
    if ix is not None:


        keep = ((ix == 0) & ((rgb.min(axis=-1) >= 0.98) | bool(keep_bg)))[..., None]
        out = np.where(keep, rgb, out)
    a[..., :3] = np.clip(out, 0.0, 1.0)
    Image.fromarray((a * 255.0 + 0.5).astype(np.uint8)).save(png)


def to_facet(scene: dict):
    sc = json.loads(json.dumps(scene))
    if sc["room"]["room_type"] not in RENDER_ROOM_TYPE:
        raise ValueError(f"room.room_type must be a renderer type {sorted(RENDER_ROOM_TYPE)}")
    spec, layout, views, id2eid, quality = r2u_render.convert(sc)
    hide = {}
    for o in sc.get("objects", []):
        h = o.get("ps2_hide")
        if h:
            hide[id2eid[str(o["id"])]] = h
    return spec, layout, views, id2eid, quality, hide


def _view_kind(v) -> str:
    return v if isinstance(v, str) else v.get("kind")


def focus_views(sc: dict) -> list:
    vs = list(sc.get("views") or [])
    if "focus" not in vs:
        return vs
    oid = sc.get("focus_object")
    if not oid or str(oid) not in {str(o.get("id")) for o in sc.get("objects", [])}:
        raise ValueError(f"scene {sc.get('meta', {}).get('scene_id')}: view 'focus' needs \"focus_object\" = an "
                         f"object id of the scene (got {oid!r})")
    return [{"kind": "focus", "object": str(oid)} if v == "focus" else v for v in vs]


def _has_focus(sc: dict) -> bool:
    return any(_view_kind(v) == "focus" for v in sc.get("views") or [])


def _view_stem(key: str) -> str:
    return key.replace(":", "_")


def _focus_alias(od: str, keys) -> None:
    import shutil
    fk = [k for k in keys if str(k).startswith("focus:")]
    if not fk:
        return
    st = _view_stem(fk[0])
    for suf in (".png", "_index.png"):
        src = os.path.join(od, st + suf)
        if os.path.exists(src):
            shutil.copyfile(src, os.path.join(od, "focus" + suf))


def view_passes(sc: dict) -> list:
    ov = sc.get("view_override") or {}
    base = {k: v for k, v in sc.items() if k != "view_override"}
    if not ov:
        return [(base, None)]
    out = []
    rest = [v for v in base["views"] if _view_kind(v) not in ov]
    if rest:
        out.append((dict(base, views=rest), None))
    for v in base["views"]:
        k = _view_kind(v)
        if k not in ov:
            continue
        o = ov[k]
        sp = dict(base, views=[v])
        for f in ("lighting", "post"):
            if f in o:
                sp[f] = o[f]
        objs = o.get("objects") or {}
        if objs:
            sp["objects"] = [dict(x, **objs.get(str(x.get("id")), {})) for x in base["objects"]]
        out.append((sp, k))
    return out


def make_service(workers: int, threads: int, lenient: bool, log_dir: str, device: str = "cpu", gpu: int = 1) -> PS2Service:
    if device == "gpu":
        if gpu not in ALLOWED_GPUS:
            raise SystemExit(f"GPU {gpu} is not allowed; allowed: {sorted(ALLOWED_GPUS)}")
        fsvc.FORBIDDEN_GPUS = frozenset(set(fsvc.FORBIDDEN_GPUS) - {gpu})
        cmd = [BLENDER, "-b", "--factory-startup", "-noaudio", "--python", WORKER_GPU, "--", "--max-assets", "200"]


        env = {"PS2_RENDER_THREADS": str(threads), "OMP_NUM_THREADS": "1", "CUDA_CACHE_MAXSIZE": "4294967296"}
        gpus = (gpu,)
    else:
        cmd = [BLENDER, "-b", "--factory-startup", "-noaudio", "--python", WORKER, "--", "--max-assets", "200"]
        env = {"PS2_RENDER_THREADS": str(threads), "CUDA_VISIBLE_DEVICES": "-1", "OMP_NUM_THREADS": "1"}
        gpus = (-1,)
    cfg = fsvc.ServiceConfig(gpus=gpus, workers_per_gpu=workers, out_root=os.path.join(PS2, "runs", "_cache"),
                             log_dir=log_dir, worker_cmd=tuple(cmd), strict=not lenient, use_cache=False,
                             extra_env=env, job_timeout=1800.0, ready_timeout=1500.0 if device == "gpu" else 240.0)
    return PS2Service(cfg, catalog=PS2Catalog())


GPU_SLOTS = 3


def acquire_gpu_slots(n: int, total: int = GPU_SLOTS, gpu: int = 1) -> list:
    import fcntl
    os.makedirs(os.path.join(PS2, "locks"), exist_ok=True)
    while True:
        held = []
        for i in range(total):
            if len(held) >= n:
                break
            f = open(os.path.join(PS2, "locks", f"gpu{gpu}_slot{i}.lock"), "w")
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                held.append(f)
            except BlockingIOError:
                f.close()
        if held:
            return held
        time.sleep(3.0)


class GpuMemSampler(threading.Thread):

    def __init__(self, pids_fn):
        super().__init__(daemon=True)
        self.pids_fn, self.stop_ev, self.peak, self.peak_sum, self.n = pids_fn, threading.Event(), {}, 0, 0

    def run(self):
        while not self.stop_ev.is_set():
            try:
                out = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"],
                                     capture_output=True, text=True, timeout=10).stdout
                pids = set(self.pids_fn())
                tot = 0
                for line in out.strip().splitlines():
                    p, m = [x.strip() for x in line.split(",")]
                    if p.isdigit() and int(p) in pids:
                        self.peak[int(p)] = max(self.peak.get(int(p), 0), int(m))
                        tot += int(m)
                self.peak_sum, self.n = max(self.peak_sum, tot), self.n + 1
            except Exception:
                pass
            self.stop_ev.wait(2.0)


def sc_quality(scenes):
    return scenes[0].get("quality", "sim") if scenes else None


def prep_scene(sc: dict, views_override, quality, preset) -> dict:
    if views_override:
        sc["views"] = views_override
    if "focus" in (sc.get("views") or []):
        sc["views"] = focus_views(sc)
    if quality:
        sc["quality"] = quality
    if preset in PRESETS:
        sc["views"] = [dict(PRESETS[preset], kind=v if isinstance(v, str) else v["kind"],
                            **({"object": v["object"]} if isinstance(v, dict) and "object" in v else {}))
                       for v in sc["views"]]
    return sc


def cmd_batch(a) -> None:
    paths = list(a.scenes or [])
    if a.list:
        paths += [l.strip() for l in open(a.list) if l.strip()]
    scenes = [json.load(open(p)) for p in paths]
    views_override = a.views.split(",") if a.views else None
    for sc in scenes:
        prep_scene(sc, views_override, a.quality, a.preset)
    if any(_has_focus(sc) for sc in scenes):
        import focus_cam
        focus_cam.install()
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()
    passes_all = [sp for sc in scenes for sp, _k in view_passes(sc)]
    proc = build_proc_assets(passes_all)
    ensure_paints(paint_ids(passes_all))
    r2u_asset_info_extend()
    slots = []
    if a.device == "gpu":
        slots = acquire_gpu_slots(a.workers, gpu=a.gpu)
        if len(slots) < a.workers:
            print(f"GPU slots: {len(slots)} of {a.workers} requested are free; running with {len(slots)} workers")
            a.workers = len(slots)
    svc = make_service(a.workers, a.threads, a.lenient, os.path.join(a.out, "_logs"), a.device, a.gpu)
    t_start = time.time()
    svc.start()
    startup_s = time.time() - t_start
    sampler = None
    if a.gpu_mem_log and a.device == "gpu":
        sampler = GpuMemSampler(lambda: [w.proc.pid for w in svc.workers if getattr(w, "proc", None)])
        sampler.start()
    rows = []

    def one(i_sc):
        i, sc = i_sc
        sid = sc.get("meta", {}).get("scene_id") or os.path.splitext(os.path.basename(paths[i]))[0]
        od = os.path.join(a.out, sid)
        os.makedirs(od, exist_ok=True)
        tw = time.time()
        try:
            out = None
            passes = view_passes(sc)
            for sp, ovk in passes:
                spec, layout, views, id2eid, quality, hide = to_facet(sp)
                ev = float((sp.get("post") or {}).get("exposure_ev") or 0.0)
                bd = (sp.get("post") or {}).get("backdrop_rgb")


                wbt = (sp.get("post") or {}).get("wb_cam_K")
                wbn = (sp.get("post") or {}).get("wb_cam_tint")
                lcct = (sp.get("post") or {}).get("lamp_cct_K")
                lsc = (sp.get("post") or {}).get("lamp_scale")
                with PS2Service._hlock:
                    PS2Service.hide_requests[spec.spec_hash()] = hide
                    PS2Service.look_requests[spec.spec_hash()] = {k: v for k, v in (
                        ("exposure_ev", ev), ("backdrop_rgb", bd), ("wb_temperature", wbt), ("wb_tint", wbn),
                        ("lamp_cct_K", lcct), ("lamp_scale", lsc)) if v}
                res = svc.render(spec, layout, views, quality, out_dir=od)
                o = r2u_render.result_json(res, id2eid)
                post = sp.get("post") or {}
                if post.get("wb_K"):
                    for v in res.meta["cameras"]:
                        p = os.path.join(od, f"{_view_stem(v)}.png")
                        if os.path.exists(p):
                            wm = str(sp["room"].get("wall", {}).get("material", ""))
                            args = (p, float(post["wb_K"]), float(post.get("wb_alpha", 1.0)),
                                    os.path.join(od, f"{_view_stem(v)}_index.png"),
                                    wm[len(PAINT_PREFIX):] if wm.startswith(PAINT_PREFIX) else None)
                            if post.get("wb_mode") == "noclip":
                                white_balance_noclip(*args, keep_bg=bool(post.get("wb_keep_bg")))
                            else:
                                white_balance(*args)
                rs = {k: c["render_s"] for k, c in res.meta["cameras"].items()}
                fcam = {vo["key"]: res.meta["cameras"].get(vr.cam.key) for vr, vo in zip(res.views, o["views"])
                        if vr.cam.kind == "focus"}
                if fcam:
                    _focus_alias(od, list(res.meta["cameras"]))
                    o["focus"] = fcam
                if out is None:
                    out = o
                    out["timings"] = res.meta.get("timings")
                    out["worker"] = res.meta.get("worker")
                    out["render_s"] = rs
                    if post.get("wb_K"):
                        out["post"] = post
                else:
                    out["views"] = list(out["views"]) + list(o["views"])
                    out["warnings"] = list(out["warnings"]) + list(o["warnings"])
                    out["cached"] = bool(out["cached"] and o["cached"])
                    out["render_s"].update(rs)
                    if o.get("focus"):
                        out.setdefault("focus", {}).update(o["focus"])
                    out.setdefault("pass_timings", []).append(res.meta.get("timings"))
                if ovk is not None:
                    out.setdefault("view_override", {})[ovk] = {"post": post, "lighting": sp.get("lighting")}
            out["wall_s"] = round(time.time() - tw, 3)
            out["ok"] = True
        except Exception as e:
            out = {"ok": False, "error": f"{type(e).__name__}: {e}", "wall_s": round(time.time() - tw, 3)}
        out["scene_id"] = sid
        json.dump(out, open(os.path.join(od, "render.json"), "w"), indent=1)
        return out

    t_r = time.time()
    with ThreadPoolExecutor(max(1, a.workers)) as ex:
        rows = list(ex.map(one, enumerate(scenes)))
    render_wall = time.time() - t_r
    if sampler:
        sampler.stop_ev.set()
        sampler.join(5)
    svc.close()
    summ = {"n": len(rows), "ok": sum(r["ok"] for r in rows), "workers": a.workers, "threads": a.threads,
            "device": a.device, "gpu": a.gpu if a.device == "gpu" else None, "preset": a.preset or sc_quality(scenes),
            "render_wall_s": round(render_wall, 2),
            "gpu_mem_peak_MiB": ({"per_worker": sorted(sampler.peak.values()), "sum": sampler.peak_sum, "samples": sampler.n}
                                 if sampler else None),
            "proc_build": proc, "worker_startup_s": round(startup_s, 2), "total_s": round(time.time() - t0, 2),
            "scenes": [{k: r.get(k) for k in ("scene_id", "ok", "error", "wall_s", "render_s", "timings", "worker")}
                       for r in rows]}
    json.dump(summ, open(os.path.join(a.out, "batch_summary.json"), "w"), indent=1)
    print(json.dumps({k: summ[k] for k in ("n", "ok", "proc_build", "worker_startup_s", "total_s")}))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("batch")
    b.add_argument("--scenes", nargs="*")
    b.add_argument("--list")
    b.add_argument("--out", required=True)
    b.add_argument("--workers", type=int, default=2)
    b.add_argument("--threads", type=int, default=8)
    b.add_argument("--quality", default=None)
    b.add_argument("--views", default=None, help="comma list, e.g. cutaway,eye_A")
    b.add_argument("--lenient", action="store_true")
    b.add_argument("--device", choices=("cpu", "gpu"), default="cpu")
    b.add_argument("--gpu", type=int, default=1)
    b.add_argument("--preset", choices=("final", "preview"), default=None)
    b.add_argument("--gpu-mem-log", action="store_true")
    a = ap.parse_args()
    if a.cmd == "batch":
        if a.device == "gpu" and (a.workers > 3 or a.threads > 4):
            raise SystemExit("GPU mode: at most 3 workers and 4 sync threads each (GPU-memory budget ~20 GB)")
        cmd_batch(a)


if __name__ == "__main__":
    main()
