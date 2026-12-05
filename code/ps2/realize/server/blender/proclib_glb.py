from __future__ import annotations

import hashlib
import importlib
import inspect
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CODE_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
if CODE_ROOT not in sys.path:
    sys.path.insert(0, CODE_ROOT)

SIZE_TOL = 0.005
ROUND_M = 1e-4


MOD_WHITELIST = {"BEVEL", "SUBSURF", "WEIGHTED_NORMAL", "SOLIDIFY", "WELD"}
SUBSURF_MAX = 2


class ProclibBuildError(RuntimeError):
    pass


def uid_of(proc: dict) -> str:
    return "ps2:" + hashlib.sha1(json.dumps(proc, sort_keys=True).encode()).hexdigest()[:20]


def tile_of(md: dict):
    t = md.get("tile") or (md.get("pat") or {}).get("tile") or [1.0, 1.0]
    return float(t[0]), float(t[1])


def load_modules(gen: str):
    spec = importlib.import_module(f"realize.proclib.{gen}.spec")
    fin = importlib.import_module(f"realize.proclib.{gen}.finish_bl")
    if not callable(getattr(fin, "finish", None)):
        raise ProclibBuildError(f"realize.proclib.{gen}.finish_bl has no finish()")
    ps = list(inspect.signature(fin.finish).parameters)
    if not ps:
        raise ProclibBuildError(f"{gen}.finish_bl.finish takes no mesh argument")
    return spec, fin


def scale_uv(md: dict, mats: dict) -> list:
    roles = md["roles"]
    tiles = np.array([tile_of(mats[r]) for r in roles], float).reshape(-1, 2)
    face_role = np.asarray(md["role"], np.int64)
    corner_role = np.repeat(face_role, np.asarray(md["sizes"], np.int64))
    uv = np.asarray(md["uv"], float).reshape(-1, 2)
    return (uv / tiles[corner_role]).tolist()


def prepare(proc: dict) -> dict:
    gen = proc["gen"]
    spec, fin = load_modules(gen)
    if int(proc.get("gv", -1)) != int(spec.GV):
        raise ProclibBuildError(f"{gen}: proc gv {proc.get('gv')} != code GV {spec.GV}; sync the code that wrote "
                                f"the scene (the GLB would not match its cache key)")
    from realize.proclib.core import params as cparams
    params = cparams.as_params(spec.Params, proc["params"])
    if cparams.to_dict(params) != proc["params"]:
        raise ProclibBuildError(f"{gen}: proc params do not round-trip through Params (unknown or missing fields)")
    dims = tuple(float(v) for v in proc["dims"])
    md = spec.mesh(params, dims, int(proc["seed"])).rounded()
    mats = proc["mats"]
    errs = []
    used = sorted({md.roles[i] for i in np.unique(md.role)}) if len(md.role) else []
    miss = [r for r in md.roles if r not in mats]
    if miss:
        errs.append(f"roles without material {miss} (used: {used})")
    if not len(md.sizes) or int(np.min(md.sizes)) < 3:
        errs.append("empty mesh or a polygon with < 3 corners")
    if len(md.idx) != int(np.sum(md.sizes)) or len(md.uv) != len(md.idx):
        errs.append(f"corner arrays differ: idx {len(md.idx)}, sum(sizes) {int(np.sum(md.sizes))}, uv {len(md.uv)}")
    if len(md.idx) and (int(np.min(md.idx)) < 0 or int(np.max(md.idx)) >= len(md.V)):
        errs.append("corner index out of range")
    if not np.all(np.isfinite(md.V)) or not np.all(np.isfinite(md.uv)):
        errs.append("non-finite vertex or UV")
    cd = np.array(md.dims())
    dev = float(np.max(np.abs(cd - np.array(dims)))) if len(md.V) else float("inf")
    if dev > SIZE_TOL:
        errs.append(f"core bbox {cd.round(4).tolist()} differs from dims {list(dims)} by {dev * 1000:.1f} mm")
    if errs:
        raise ProclibBuildError(f"{gen}: " + "; ".join(errs))
    d = md.to_dict()
    d["uv"] = scale_uv(d, mats)
    return {"gen": gen, "spec": spec, "finish": fin.finish, "params": params, "mesh": d, "mats": mats,
            "core_dims": cd.tolist(), "core_tris": md.n_tris}


def _clear(bpy):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for m in list(bpy.data.meshes):
        if m.users == 0:
            bpy.data.meshes.remove(m)
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)


def _role_of(name, roles, i, mats):
    base = (name or "").split(".")[0]
    r = base.rsplit("_", 1)[-1] if base.startswith("pl_") else None
    if r in mats:
        return r
    if i < len(roles) and roles[i] in mats:
        return roles[i]
    raise ProclibBuildError(f"material slot {i} ({name!r}) maps to no role of {sorted(mats)}")


def build_one(spec: dict, out_dir: str, acg_root: str, make_material, info: dict | None = None) -> dict:
    import bpy
    from mathutils import Matrix

    t0 = time.time()
    uid = spec["uid"]
    uidh = uid.split(":", 1)[1]
    proc = spec["proc"]
    if uid_of(proc) != uid:
        print(f"proclib_glb: warning: {uid} is not the hash of its proc dict ({uid_of(proc)})")
    prep = prepare(proc)
    gen, mats = prep["gen"], prep["mats"]
    t1 = time.time()
    _clear(bpy)
    coll = prep["finish"](prep["mesh"], prep["params"])
    scene_coll = bpy.context.scene.collection
    if coll.name not in scene_coll.children.keys():
        scene_coll.children.link(coll)
    obs = [o for o in coll.all_objects if o.type == "MESH"]
    if not obs:
        raise ProclibBuildError(f"{gen}.finish_bl returned no mesh object")
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    for m in ob.modifiers:
        if m.type not in MOD_WHITELIST or (m.type == "SUBSURF" and max(m.levels, m.render_levels) > SUBSURF_MAX):
            raise ProclibBuildError(f"{gen}: modifier {m.type} not in the whitelist")
    me = ob.data
    if ob.matrix_world != Matrix.Identity(4):
        me.transform(ob.matrix_world)
        ob.matrix_world = Matrix.Identity(4)

    roles = prep["mesh"]["roles"]
    olds, news = [], []
    for i in range(len(me.materials)):
        old = me.materials[i]
        role = _role_of(old.name if old else None, roles, i, mats)
        new = make_material(role, mats[role], acg_root, out_dir, uidh)
        me.materials[i] = new
        olds.append(old)
        news.append((new, role))
    for old in olds:
        if old is not None and old.users == 0:
            bpy.data.materials.remove(old)
    for new, role in news:
        new.name = f"pl_{gen}_{role}"

    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3).astype(np.float64)
    mn, mx = co.min(0), co.max(0)
    co = co + np.array([-(mn[0] + mx[0]) / 2, -(mn[1] + mx[1]) / 2, -mn[2]])
    co = np.round(co / ROUND_M) * ROUND_M
    me.vertices.foreach_set("co", co.ravel().astype(np.float32))
    me.update()
    size = mx - mn
    dev = float(np.max(np.abs(size - np.array(proc["dims"], float))))
    if dev > SIZE_TOL:
        raise ProclibBuildError(f"{uid} ({gen}): finished bbox {size.round(4).tolist()} differs from dims "
                                f"{proc['dims']} by {dev * 1000:.1f} mm > {SIZE_TOL * 1000:.0f} mm; no GLB written")
    me.calc_loop_triangles()
    tris = len(me.loop_triangles)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    glb = f"{uidh}.glb"
    bpy.ops.export_scene.gltf(filepath=os.path.join(out_dir, glb), export_format="GLB", use_selection=True,
                              export_image_format="JPEG", export_jpeg_quality=88, export_materials="EXPORT",
                              export_apply=True, export_yup=True)
    missing = []
    for role, md in mats.items():
        if md.get("acg"):
            fid = md["acg"].split(":", 1)[1] if md["acg"].startswith("acg:") else md["acg"]
            p = os.path.join(acg_root, fid, f"{fid}_2K-JPG_Color.jpg")
            if not os.path.exists(p):
                missing.append(p)
    print(f"proclib_glb: {uid} gen={gen} tris={tris} size={[round(float(s), 4) for s in size]} "
          f"dev_mm={dev * 1000:.2f} missing_tex={len(missing)} s={time.time() - t0:.2f}")
    if info is not None:
        info.update({"gen": gen, "tris": tris, "core_tris": prep["core_tris"], "dev_mm": round(dev * 1000, 3),
                     "missing_tex": missing, "t_prepare_s": round(t1 - t0, 3), "t_total_s": round(time.time() - t0, 3)})
    return {"uid": uid, "glb": glb, "size": [round(float(s), 5) for s in size], "type": spec.get("type", "proc")}
