from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from collections import OrderedDict

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import imgio
import staging

LIB_NAME = "facet_lib"
TINT_PROP = "facet_tint"
PLANE_PROP = "facet_plane"
PLANE_D_PROP = "facet_plane_d"


def mat4(rows) -> Matrix:
    return Matrix([list(r) for r in rows])


def rot3_to_mat4(loc, rot3) -> Matrix:
    m = Matrix.Identity(4)
    for i in range(3):
        for j in range(3):
            m[i][j] = rot3[i][j]
        m[i][3] = loc[i]
    return m


def mesh_world_verts(objs) -> np.ndarray:
    pts = []
    for o in objs:
        me = o.data
        n = len(me.vertices)
        if not n:
            continue
        co = np.empty(n * 3, dtype=np.float64)
        me.vertices.foreach_get("co", co)
        M = np.array(o.matrix_world)
        pts.append(co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3])
    return np.concatenate(pts, 0) if pts else np.zeros((0, 3))


def same_value(cur, val) -> bool:
    if isinstance(val, str | bool | int) and not isinstance(val, float):
        return cur == val
    a = np.asarray(tuple(cur) if hasattr(cur, "__len__") else cur, dtype=np.float64)
    b = np.asarray(val, dtype=np.float64)
    return a.shape == b.shape and bool(np.allclose(a, b, rtol=1e-6, atol=1e-7))


def box_uv(p: np.ndarray, n: np.ndarray) -> tuple[float, float]:
    if abs(n[2]) > 0.7:
        return float(p[0]), float(p[1])
    if abs(n[0]) >= abs(n[1]):
        return float(p[1]), float(p[2])
    return float(p[0]), float(p[2])


class Worker:
    def __init__(self, max_assets: int = 300) -> None:
        self.max_assets = max_assets
        self.assets: OrderedDict[str, dict] = OrderedDict()
        self.surface_mats: dict[tuple, bpy.types.Material] = {}
        self.fixed_mats: dict[str, bpy.types.Material] = {}
        self.hits = self.misses = 0
        self.cut_emission = 1.0
        self._init_state()
        self.devices = self._setup()

        self.stage = staging.make_stage(bpy.app.tempdir or None)
        self.stage_rgb = os.path.join(self.stage, "rgb.png")
        self.file_out.base_path = self.stage
        self.file_out.file_slots[0].path = "idx_"
        bpy.context.scene.render.filepath = self.stage_rgb
        self.warmup_s = self._warmup()


    def _setup(self) -> list[str]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        prefs = bpy.context.preferences.addons["cycles"].preferences
        _be = os.environ.get("PS2_GPU_BACKEND", "CUDA")
        prefs.compute_device_type = _be
        prefs.refresh_devices()
        used = []
        for d in prefs.devices:
            d.use = d.type == _be
            if d.use:
                used.append(f"{_be}: {d.name} (ps2 worker_gpu)")
        if not used:
            raise RuntimeError(f"no usable {_be} device (devices={[(d.type, d.name) for d in prefs.devices]})")
        sc.render.engine = "CYCLES"
        sc.cycles.device = "GPU"
        sc.render.use_persistent_data = True
        sc.render.film_transparent = False
        sc.frame_current = 1
        vl = sc.view_layers[0]
        vl.use_pass_object_index = True
        self.coll = {}
        for name in ("facet_shell", "facet_objects", "facet_lights", "facet_import"):
            c = bpy.data.collections.new(name)
            sc.collection.children.link(c)
            self.coll[name] = c
        self.lib = bpy.data.collections.new(LIB_NAME)
        self.lib.use_fake_user = True
        cam = bpy.data.objects.new("facet_cam", bpy.data.cameras.new("facet_cam"))
        sc.collection.objects.link(cam)
        sc.camera = cam
        self.cam = cam

        w = bpy.data.worlds.new("facet_world")
        sc.world = w
        w.use_nodes = True
        nt = w.node_tree
        nt.nodes.clear()
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        bg_h = nt.nodes.new("ShaderNodeBackground")
        bg_f = nt.nodes.new("ShaderNodeBackground")
        lp = nt.nodes.new("ShaderNodeLightPath")
        mix = nt.nodes.new("ShaderNodeMixShader")
        out = nt.nodes.new("ShaderNodeOutputWorld")
        nt.links.new(env.outputs["Color"], bg_h.inputs["Color"])
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
        nt.links.new(bg_h.outputs["Background"], mix.inputs[1])
        nt.links.new(bg_f.outputs["Background"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
        self.world_nodes = {"env": env, "bg_h": bg_h, "bg_f": bg_f}
        self.world_hdri = None

        sc.use_nodes = True
        ct = sc.node_tree
        ct.nodes.clear()
        rl = ct.nodes.new("CompositorNodeRLayers")
        comp = ct.nodes.new("CompositorNodeComposite")
        fo = ct.nodes.new("CompositorNodeOutputFile")
        fo.format.file_format = "OPEN_EXR"
        fo.format.color_depth = "32"
        fo.format.exr_codec = "ZIP"
        fo.format.color_mode = "BW"
        ct.links.new(rl.outputs["Image"], comp.inputs["Image"])
        ct.links.new(rl.outputs["IndexOB"], fo.inputs[0])
        self.file_out = fo
        return used

    def _warmup(self) -> float:
        t0 = time.time()
        me = bpy.data.meshes.new("warm")
        me.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
        ob = bpy.data.objects.new("warm", me)
        self.coll["facet_shell"].objects.link(ob)
        sc = bpy.context.scene
        self.cam.matrix_world = Matrix.Translation((0, 0, 5))
        sc.render.resolution_x, sc.render.resolution_y = 32, 24
        sc.render.resolution_percentage = 100
        sc.cycles.samples = 1
        sc.cycles.use_denoising = True
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
        sc.cycles.denoising_use_gpu = True
        bpy.ops.render.render(write_still=False)
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
        staging.clear(self.stage)
        return time.time() - t0


    def _tint_chain(self, nt, src, dst) -> None:
        attr = nt.nodes.new("ShaderNodeAttribute")
        attr.attribute_type = "OBJECT"
        attr.attribute_name = TINT_PROP
        add = nt.nodes.new("ShaderNodeVectorMath")
        add.operation = "ADD"
        add.inputs[1].default_value = (0.5, 1.0, 1.0)
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        nt.links.new(attr.outputs["Vector"], add.inputs[0])
        nt.links.new(add.outputs["Vector"], sep.inputs[0])
        nt.links.new(sep.outputs["X"], hsv.inputs["Hue"])
        nt.links.new(sep.outputs["Y"], hsv.inputs["Saturation"])
        nt.links.new(sep.outputs["Z"], hsv.inputs["Value"])
        if isinstance(src, (tuple, list)):
            hsv.inputs["Color"].default_value = tuple(src)
        else:
            nt.links.new(src, hsv.inputs["Color"])
        nt.links.new(hsv.outputs["Color"], dst)

    def _camhide(self, m) -> None:
        if not m.use_nodes or m.node_tree is None or m.get("_facet_camhide"):
            return
        nt = m.node_tree
        for out in [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.target in ("ALL", "CYCLES")]:
            surf = out.inputs["Surface"]
            if not surf.is_linked:
                continue
            src = surf.links[0].from_socket
            geo = nt.nodes.new("ShaderNodeNewGeometry")
            cd = nt.nodes.new("ShaderNodeCameraData")
            an = nt.nodes.new("ShaderNodeAttribute")
            an.attribute_type = "OBJECT"
            an.attribute_name = PLANE_PROP
            ad = nt.nodes.new("ShaderNodeAttribute")
            ad.attribute_type = "OBJECT"
            ad.attribute_name = PLANE_D_PROP
            sc = nt.nodes.new("ShaderNodeVectorMath")
            sc.operation = "SCALE"
            nt.links.new(geo.outputs["Incoming"], sc.inputs[0])
            nt.links.new(cd.outputs["View Distance"], sc.inputs["Scale"])
            campos = nt.nodes.new("ShaderNodeVectorMath")
            campos.operation = "ADD"
            nt.links.new(geo.outputs["Position"], campos.inputs[0])
            nt.links.new(sc.outputs["Vector"], campos.inputs[1])
            dot = nt.nodes.new("ShaderNodeVectorMath")
            dot.operation = "DOT_PRODUCT"
            nt.links.new(campos.outputs["Vector"], dot.inputs[0])
            nt.links.new(an.outputs["Vector"], dot.inputs[1])
            beyond = nt.nodes.new("ShaderNodeMath")
            beyond.operation = "GREATER_THAN"
            nt.links.new(dot.outputs["Value"], beyond.inputs[0])
            nt.links.new(ad.outputs["Fac"], beyond.inputs[1])
            ln = nt.nodes.new("ShaderNodeVectorMath")
            ln.operation = "LENGTH"
            nt.links.new(an.outputs["Vector"], ln.inputs[0])
            has = nt.nodes.new("ShaderNodeMath")
            has.operation = "GREATER_THAN"
            nt.links.new(ln.outputs["Value"], has.inputs[0])
            has.inputs[1].default_value = 0.5
            lp = nt.nodes.new("ShaderNodeLightPath")
            m1 = nt.nodes.new("ShaderNodeMath")
            m1.operation = "MULTIPLY"
            nt.links.new(beyond.outputs["Value"], m1.inputs[0])
            nt.links.new(has.outputs["Value"], m1.inputs[1])
            m2 = nt.nodes.new("ShaderNodeMath")
            m2.operation = "MULTIPLY"
            nt.links.new(m1.outputs["Value"], m2.inputs[0])
            nt.links.new(lp.outputs["Is Camera Ray"], m2.inputs[1])
            tr = nt.nodes.new("ShaderNodeBsdfTransparent")
            mix = nt.nodes.new("ShaderNodeMixShader")
            nt.links.new(m2.outputs["Value"], mix.inputs["Fac"])
            nt.links.new(src, mix.inputs[1])
            nt.links.new(tr.outputs["BSDF"], mix.inputs[2])
            nt.links.new(mix.outputs["Shader"], surf)
        m["_facet_camhide"] = 1

    def _tint_material(self, m) -> bool:
        if not m.use_nodes or m.node_tree is None:
            return False
        nt = m.node_tree
        done = False
        for node in list(nt.nodes):
            if node.type != "BSDF_PRINCIPLED":
                continue
            base = node.inputs["Base Color"]
            if base.is_linked:
                link = base.links[0]
                src = link.from_socket
                nt.links.remove(link)
                self._tint_chain(nt, src, base)
            else:
                self._tint_chain(nt, tuple(base.default_value), base)
            done = True
        return done

    def _image(self, path: str, colorspace: str):
        img = bpy.data.images.load(path, check_existing=True)
        img.colorspace_settings.name = colorspace
        return img

    def surface_material(self, role: str, surf: dict | None):
        key = (role, surf["id"] if surf else None, surf.get("normal_strength") if surf else None)
        if key in self.surface_mats:
            return self.surface_mats[key]
        m = bpy.data.materials.new(f"surf_{role}_{surf['id'] if surf else 'none'}")
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        rec = surf.get("mat") if surf else None
        if rec is None:
            srgb = (0.8, 0.8, 0.8)
            lin = tuple(((c + 0.055) / 1.055) ** 2.4 for c in srgb) + (1.0,)
            self._tint_chain(nt, lin, bsdf.inputs["Base Color"])
            bsdf.inputs["Roughness"].default_value = 0.8
        else:
            maps = rec["maps"]
            tc = nt.nodes.new("ShaderNodeTexCoord")
            mp = nt.nodes.new("ShaderNodeMapping")
            sx, sy = rec["size_m"]
            mp.inputs["Scale"].default_value = (1.0 / max(sx, 1e-3), 1.0 / max(sy, 1e-3), 1.0)
            nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

            def tex(kind, cs):
                if kind not in maps or not os.path.exists(maps[kind]):
                    return None
                t = nt.nodes.new("ShaderNodeTexImage")
                t.image = self._image(maps[kind], cs)
                nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
                return t

            col = tex("Color", "sRGB")
            if col is not None:
                self._tint_chain(nt, col.outputs["Color"], bsdf.inputs["Base Color"])
            else:
                self._tint_chain(nt, (0.6, 0.6, 0.6, 1.0), bsdf.inputs["Base Color"])
            rough = tex("Roughness", "Non-Color")
            if rough is not None:
                nt.links.new(rough.outputs["Color"], bsdf.inputs["Roughness"])
            nrm = tex("NormalGL", "Non-Color")
            if nrm is not None:
                nm = nt.nodes.new("ShaderNodeNormalMap")
                nm.inputs["Strength"].default_value = float(surf.get("normal_strength", 0.6))
                nt.links.new(nrm.outputs["Color"], nm.inputs["Color"])
                nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
            met = tex("Metalness", "Non-Color")
            if met is not None:
                nt.links.new(met.outputs["Color"], bsdf.inputs["Metallic"])
        self._camhide(m)
        self.surface_mats[key] = m
        return m

    def fixed_material(self, role: str):
        if role in self.fixed_mats:
            return self.fixed_mats[role]
        spec = {
            "cut": ((0.80, 0.80, 0.78), 0.9, 0.0),
            "trim": ((0.82, 0.82, 0.80), 0.35, 0.0),
            "door": ((0.78, 0.78, 0.76), 0.4, 0.0),
            "ceiling": ((0.85, 0.85, 0.85), 0.95, 0.0),
            "metal": ((0.60, 0.60, 0.60), 0.3, 1.0),
        }[role]
        m = bpy.data.materials.new(f"fixed_{role}")
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*spec[0], 1.0)
        b.inputs["Roughness"].default_value = spec[1]
        b.inputs["Metallic"].default_value = spec[2]
        if role == "cut":


            b.inputs["Emission Color"].default_value = (*spec[0], 1.0)
            b.inputs["Emission Strength"].default_value = float(self.cut_emission)
        self._camhide(m)
        self.fixed_mats[role] = m
        return m

    def role_material(self, role: str, plan: dict):
        if role in ("wall", "floor", "rug", "rug_border"):
            return self.surface_material(role, plan["surfaces"].get(role))
        return self.fixed_material(role)


    def get_asset(self, a: dict) -> dict:
        uid = a["uid"]
        if uid in self.assets:
            self.assets.move_to_end(uid)
            self.hits += 1
            return self.assets[uid]
        self.misses += 1
        t0 = time.time()
        before = {k: set(getattr(bpy.data, k)) for k in ("objects", "meshes", "materials", "images", "actions",
                                                          "armatures", "cameras", "lights")}
        vl = bpy.context.view_layer
        vl.active_layer_collection = vl.layer_collection.children["facet_import"]
        bpy.ops.import_scene.gltf(filepath=a["glb"], merge_vertices=False)
        new_objs = [o for o in bpy.data.objects if o not in before["objects"]]
        C = (Matrix.Translation(Vector(a["offset"])) @ Matrix.Rotation(a["rot_z"], 4, "Z")
             @ Matrix.Scale(a["scale"], 4))
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        templates = []
        for i, o in enumerate(new_objs):
            if o.type != "MESH" or len(o.data.vertices) == 0:
                continue
            deformed = bool(o.modifiers) or (o.parent is not None and o.parent.type == "ARMATURE") or \
                o.data.shape_keys is not None
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True,
                                                 depsgraph=dg) if deformed else o.data
            t = bpy.data.objects.new(f"lib_{uid[:8]}_{i}", me)
            for k, slot in enumerate(o.material_slots):
                if slot.link == "OBJECT" and k < len(t.material_slots):
                    t.material_slots[k].link = "OBJECT"
                    t.material_slots[k].material = slot.material
            t["_M"] = [list(r) for r in (C @ o.matrix_world)]
            templates.append(t)
        bpy.data.batch_remove(new_objs)

        for t in templates:
            t.matrix_world = mat4(t["_M"])
        P = mesh_world_verts(templates)
        if len(P) == 0:
            raise RuntimeError(f"asset {uid}: no mesh geometry")
        mn, mx = P.min(0), P.max(0)
        shift = Matrix.Translation(Vector((-(mn[0] + mx[0]) / 2, -(mn[1] + mx[1]) / 2, -mn[2])))
        for t in templates:
            t["_M"] = [list(r) for r in (shift @ mat4(t["_M"]))]
            self.lib.objects.link(t)
        mats = [m for m in bpy.data.materials if m not in before["materials"]]
        tinted = sum(self._tint_material(m) for m in mats)
        for m in mats:
            self._camhide(m)
        entry = {
            "templates": templates, "dims": [float(x) for x in (mx - mn)],
            "ids": {k: [x for x in getattr(bpy.data, k) if x not in before[k]] for k in
                    ("meshes", "materials", "images", "actions", "armatures")},
            "import_s": time.time() - t0, "n_tinted": int(tinted), "n_mats": len(mats),
        }
        self.assets[uid] = entry
        return entry

    def evict(self, keep: set[str]) -> None:
        evicted = False
        while len(self.assets) > self.max_assets:
            uid = next((u for u in self.assets if u not in keep), None)
            if uid is None:
                break
            e = self.assets.pop(uid)
            ids = list(e["templates"])
            for k in ("meshes", "materials", "images", "actions", "armatures"):
                ids += [x for x in e["ids"][k] if x is not None]
            try:
                bpy.data.batch_remove(ids)
            except Exception:
                pass
            evicted = True
        if evicted:


            sc = bpy.context.scene
            sc.render.use_persistent_data = False
            sc.render.use_persistent_data = True


    def reset(self) -> None:
        ids = []
        for name in ("facet_shell", "facet_objects", "facet_lights", "facet_import"):
            ids += list(self.coll[name].objects)
        ids += [x for x in self.shell_data + self.light_data if x is not None]
        for e in self.placed.values():
            ids += [x for x in e["data"] if x is not None]
        if ids:
            bpy.data.batch_remove(ids)
        self.shell_key = self.lights_key = None
        self.shell_data, self.light_data, self.placed = [], [], {}

    def _init_state(self) -> None:
        self.shell_key = self.lights_key = None
        self.shell_data: list = []
        self.light_data: list = []
        self.placed: dict[str, dict] = {}

    @staticmethod
    def _key(obj) -> str:
        return json.dumps(obj, sort_keys=True)

    @staticmethod
    def _set_prop(ob, name: str, value) -> None:
        cur = ob.get(name)
        if isinstance(value, list):
            same = cur is not None and len(cur) == len(value) and all(abs(a - b) < 1e-9 for a, b in zip(cur, value))
        else:
            same = cur == value
        if not same:
            ob[name] = value
            ob.update_tag()


    def sync_shell(self, plan: dict) -> str:
        key = self._key(plan["shell"]["prisms"])
        if key != self.shell_key:
            old = list(self.coll["facet_shell"].objects) + self.shell_data
            if old:
                bpy.data.batch_remove(old)
            self.shell_data = []
            self.build_shell(plan)
            self.shell_key = key
            action = "rebuilt"
        else:
            action = "kept"
            for ob in self.coll["facet_shell"].objects:
                for i, r in enumerate(ob["_roles"]):
                    m = self.role_material(r, plan)
                    if ob.data.materials[i] != m:
                        ob.data.materials[i] = m
        tints = {k: plan["surfaces"][k]["tint"] for k in ("wall", "floor", "rug") if plan["surfaces"].get(k)}
        for ob in self.coll["facet_shell"].objects:
            t = tints.get(ob["_surface"])
            self._set_prop(ob, TINT_PROP, [t[0], t[1] - 1.0, t[2] - 1.0] if t else [0.0, 0.0, 0.0])
        return action

    def build_shell(self, plan: dict) -> None:
        groups: dict[tuple, list] = {}
        for p in plan["shell"]["prisms"]:
            groups.setdefault((p["group"], p["eid"]), []).append(p)
        eid_index = plan["pass_index"]
        for (group, eid), prisms in groups.items():
            roles: list[str] = []
            verts, faces, fmat, uvs = [], [], [], []
            for p in prisms:
                poly = p["polygon"]
                n = len(poly)
                base = len(verts)
                z0, z1 = p["z0"], p["z1"]
                verts += [(x, y, z0) for x, y in poly] + [(x, y, z1) for x, y in poly]
                top_role = p.get("top_mat") or p["mat"]
                bottom_role = p.get("bottom_mat") or p["mat"]
                side_roles = p.get("side_mats") or [p["mat"]] * n
                for r in (top_role, bottom_role, *side_roles):
                    if r not in roles:
                        roles.append(r)
                fl = [(list(reversed(range(n))), bottom_role, np.array([0.0, 0.0, -1.0])),
                      (list(range(n, 2 * n)), top_role, np.array([0.0, 0.0, 1.0]))]
                for i in range(n):
                    j = (i + 1) % n
                    e = np.array(poly[j]) - np.array(poly[i])
                    nn = np.array([e[1], -e[0], 0.0]) / max(np.linalg.norm(e), 1e-9)
                    fl.append(([i, j, n + j, n + i], side_roles[i], nn))
                for idx, role, nn in fl:
                    faces.append(tuple(base + k for k in idx))
                    fmat.append(roles.index(role))
                    for k in idx:
                        uvs.append(box_uv(np.array(verts[base + k]), nn))
            me = bpy.data.meshes.new(f"shell_{group}")
            me.from_pydata(verts, [], faces)
            uv = me.uv_layers.new(name="UVMap")
            uv.data.foreach_set("uv", np.asarray(uvs, dtype=np.float32).ravel())
            me.polygons.foreach_set("material_index", np.asarray(fmat, dtype=np.int32))
            for r in roles:
                me.materials.append(self.role_material(r, plan))
            me.update()
            ob = bpy.data.objects.new(f"shell_{group}", me)
            ob["facet_group"] = group
            ob["facet_eid"] = eid or ""
            ob["_roles"] = roles
            ob["_surface"] = "rug" if group == "rug" else ("wall" if group.startswith("wall") else group)
            plane = plan["shell"]["hide_planes"].get(group)
            ob[PLANE_PROP] = list(plane[:3]) if plane else [0.0, 0.0, 0.0]
            ob[PLANE_D_PROP] = float(plane[3]) if plane else 0.0
            ob.pass_index = int(eid_index.get(eid, 0)) if eid else 0
            self.coll["facet_shell"].objects.link(ob)
            self.shell_data.append(me)


    def sync_objects(self, plan: dict) -> tuple[dict, dict]:
        want = {o["eid"]: o for o in plan["objects"]}
        lamps_on = bool(plan["lights"]["lamps_on"])
        stats = {"kept": 0, "added": 0, "removed": 0}

        def okey(o):
            return self._key([o["asset"]["uid"], o["pose"], o["pass_index"], bool(o.get("lamp")) and lamps_on,
                              o.get("lamp"), o.get("hide_plane")])

        for eid in list(self.placed):
            e = self.placed[eid]
            if eid not in want or e["key"] != okey(want[eid]):
                bpy.data.batch_remove([x for x in e["objs"] + e["data"] if x is not None])
                del self.placed[eid]
                stats["removed"] += 1
        info: dict[str, dict] = {}
        for eid, o in want.items():
            tint = o["tint"]
            tv = [tint[0], tint[1] - 1.0, tint[2] - 1.0]
            if eid in self.placed:
                for c in self.placed[eid]["inst"]:
                    self._set_prop(c, TINT_PROP, tv)
                info[eid] = self.placed[eid]["info"]
                stats["kept"] += 1
                continue
            e = self.get_asset(o["asset"])
            p = o["pose"]
            w, d, h = (max(x, 1e-4) for x in e["dims"])
            sx, sy, sz = p["size"]
            S = Matrix.Diagonal(Vector((sx / w, sy / d, sz / h, 1.0)))
            P = Matrix.Translation(Vector((p["x"], p["y"], p["z"]))) @ Matrix.Rotation(p["yaw"], 4, "Z") @ S
            inst = []
            for t in e["templates"]:
                c = t.copy()
                c.matrix_world = P @ mat4(t["_M"])
                c.pass_index = int(o["pass_index"])
                c[TINT_PROP] = tv
                hp = o.get("hide_plane")
                c[PLANE_PROP] = list(hp[:3]) if hp else [0.0, 0.0, 0.0]
                c[PLANE_D_PROP] = float(hp[3]) if hp else 0.0
                c["facet_eid"] = eid
                if o.get("type") == "curtain":


                    c.visible_shadow = False
                    c.visible_diffuse = False
                    c.visible_glossy = False
                    c.visible_transmission = False
                self.coll["facet_objects"].objects.link(c)
                inst.append(c)
            objs, data = list(inst), []
            if o.get("lamp") and lamps_on:
                lp = o["lamp"]
                bulb = P @ Vector((0.0, 0.0, lp["height_frac"] * h))
                lo, ld = self._lamp_light(eid, bulb, lp, inst)
                objs.append(lo)
                data += ld
            ratios = [sx / w, sy / d, sz / h]
            inf = {"dims": e["dims"], "scale": ratios, "anisotropy": max(ratios) / max(min(ratios), 1e-9),
                   "import_s": round(e["import_s"], 3)}
            self.placed[eid] = {"key": okey(o), "uid": o["asset"]["uid"], "inst": inst, "objs": objs, "data": data,
                                "info": inf}
            info[eid] = inf
            stats["added"] += 1
        return info, stats


    def _light(self, name, kind, watts, cct, matrix, **kw):
        L = bpy.data.lights.new(name, kind)
        L.energy = float(watts)
        for k, v in kw.items():
            setattr(L, k, v)
        L.use_nodes = True
        nt = L.node_tree
        em = next(n for n in nt.nodes if n.type == "EMISSION")
        bb = nt.nodes.new("ShaderNodeBlackbody")
        bb.inputs["Temperature"].default_value = float(cct)
        nt.links.new(bb.outputs["Color"], em.inputs["Color"])
        ob = bpy.data.objects.new(name, L)
        ob.matrix_world = matrix
        ob.visible_camera = False
        self.coll["facet_lights"].objects.link(ob)
        return ob, L

    def _lamp_light(self, eid, bulb, lp, inst) -> tuple:
        ob, L = self._light(f"lamp_{eid}", "POINT", lp["watts"], lp["cct_K"], Matrix.Translation(bulb),
                            shadow_soft_size=0.06)
        data = [L]

        try:
            coll = bpy.data.collections.new(f"blk_{eid}")
            for o in inst:
                coll.objects.link(o)
            for co in coll.collection_objects:
                co.light_linking.link_state = "EXCLUDE"
            ob.light_linking.blocker_collection = coll
            data.append(coll)
        except Exception:
            pass
        return ob, data

    def sync_lights(self, plan: dict) -> str:
        L = plan["lights"]
        key = self._key([L["ceiling"], L["windows"]])
        if key == self.lights_key:
            return "kept"
        old = [o for o in self.coll["facet_lights"].objects if not o.name.startswith("lamp_")] + self.light_data
        if old:
            bpy.data.batch_remove(old)
        self.light_data = []
        c = L["ceiling"]
        _, d = self._light("ceiling", "AREA", c["watts"], c["cct_K"], Matrix.Translation(Vector(c["location"])),
                           shape="RECTANGLE", size=float(c["size"][0]), size_y=float(c["size"][1]))
        self.light_data.append(d)
        for wl in L["windows"]:
            _, d = self._light(wl["name"], "AREA", wl["watts"], wl["cct_K"],
                               rot3_to_mat4(wl["location"], wl["rotation"]), shape="RECTANGLE",
                               size=float(wl["size"][0]), size_y=float(wl["size"][1]))
            self.light_data.append(d)
        self.lights_key = key
        return "rebuilt"

    def sync_world(self, plan: dict) -> None:
        w = plan["world"]
        n = self.world_nodes
        if w["hdri"] and w["hdri"] != self.world_hdri:
            n["env"].image = bpy.data.images.load(w["hdri"], check_existing=True)
            self.world_hdri = w["hdri"]
        nt = bpy.context.scene.world.node_tree
        if w["hdri"]:
            if not n["bg_h"].inputs["Color"].is_linked:
                nt.links.new(n["env"].outputs["Color"], n["bg_h"].inputs["Color"])
        else:
            for lk in list(n["bg_h"].inputs["Color"].links):
                nt.links.remove(lk)
            n["bg_h"].inputs["Color"].default_value = (0.5, 0.5, 0.5, 1.0)
        for sock, val in ((n["bg_h"].inputs["Strength"], float(w["strength"])),
                          (n["bg_f"].inputs["Color"], (*w["backdrop_rgb"], 1.0)),
                          (n["bg_f"].inputs["Strength"], 1.0)):
            if not same_value(sock.default_value, val):
                sock.default_value = val

    @staticmethod
    def _assign(obj, attr: str, value) -> None:
        if not same_value(getattr(obj, attr), value):
            setattr(obj, attr, value)

    def configure(self, plan: dict) -> None:
        sc = bpy.context.scene
        lk = plan["look"]
        A = self._assign
        if float(lk.get("cut_emission", 1.0)) != self.cut_emission:
            self.cut_emission = float(lk.get("cut_emission", 1.0))
            if "cut" in self.fixed_mats:
                b = self.fixed_mats["cut"].node_tree.nodes["Principled BSDF"]
                b.inputs["Emission Strength"].default_value = self.cut_emission
        vs = sc.view_settings
        A(vs, "view_transform", lk["view_transform"])
        try:
            A(vs, "look", lk["look"])
        except TypeError:
            A(vs, "look", "None")
        A(vs, "exposure", float(lk["exposure"]))
        _wbt = lk.get("wb_temperature")
        A(vs, "use_white_balance", bool(_wbt))
        if _wbt:
            A(vs, "white_balance_temperature", float(_wbt))
            A(vs, "white_balance_tint", float(lk.get("wb_tint", 0.0)))
        cy = sc.cycles
        for attr, val in (("use_adaptive_sampling", True), ("adaptive_threshold", float(lk["adaptive_threshold"])),
                          ("max_bounces", int(lk["max_bounces"])), ("diffuse_bounces", int(lk["diffuse_bounces"])),
                          ("glossy_bounces", int(lk["glossy_bounces"])),
                          ("transmission_bounces", int(lk["transmission_bounces"])),
                          ("transparent_max_bounces", int(lk["transparent_bounces"])),
                          ("caustics_reflective", False), ("caustics_refractive", False),
                          ("sample_clamp_indirect", float(lk["clamp_indirect"])),
                          ("use_light_tree", bool(lk["light_tree"])), ("use_denoising", bool(plan["denoise"])),
                          ("denoiser", "OPENIMAGEDENOISE"), ("denoising_input_passes", "RGB_ALBEDO_NORMAL"),
                          ("denoising_prefilter", "ACCURATE"), ("denoising_use_gpu", True)):
            A(cy, attr, val)
        im = sc.render.image_settings
        for attr, val in (("file_format", "PNG"), ("color_mode", "RGB"),
                          ("color_depth", "16" if plan.get("png_16bit") else "8"), ("compression", 15)):
            A(im, attr, val)


    def set_camera(self, v: dict) -> None:
        cam = self.cam
        cam.matrix_world = rot3_to_mat4(v["location"], v["rotation"])
        cd = cam.data
        A = self._assign
        A(cd, "sensor_fit", "HORIZONTAL")
        A(cd, "sensor_width", float(v["sensor_mm"]))
        if v["ortho_scale"] is not None:
            A(cd, "type", "ORTHO")
            A(cd, "ortho_scale", float(v["ortho_scale"]))
        else:
            A(cd, "type", "PERSP")
            A(cd, "lens", float(v["lens_mm"]))
        A(cd, "shift_x", float(v["shift"][0]))
        A(cd, "shift_y", float(v["shift"][1]))
        A(cd, "clip_start", float(v["clip"][0]))
        A(cd, "clip_end", float(v["clip"][1]))
        sc = bpy.context.scene
        A(sc.render, "resolution_x", int(v["width"]))
        A(sc.render, "resolution_y", int(v["height"]))
        A(sc.render, "resolution_percentage", 100)
        A(sc.cycles, "samples", int(v["samples"]))

    def read_index(self, path: str) -> tuple[np.ndarray, float]:

        v = imgio.read_single(path).astype(np.float64)
        r = np.rint(v)
        return r.astype(np.int64), float(np.abs(v - r).max()) if v.size else 0.0

    def render(self, plan: dict) -> dict:
        try:
            return self._render(plan)
        except Exception:
            self.reset()
            raise

    def _render(self, plan: dict) -> dict:
        T: dict = {}
        t0 = time.time()
        out_dir = plan["out_dir"]
        os.makedirs(out_dir, exist_ok=True)
        keep = {o["asset"]["uid"] for o in plan["objects"]} | {e["uid"] for e in self.placed.values()}
        self.evict(keep)
        miss0 = self.misses
        self.configure(plan)
        self.sync_world(plan)
        T["shell"] = self.sync_shell(plan)
        t_a = time.time()
        info, ostats = self.sync_objects(plan)
        T["objects_s"] = time.time() - t_a
        T["objects"] = ostats
        T["lights"] = self.sync_lights(plan)
        T["build_s"] = time.time() - t0
        T["assets_imported"] = self.misses - miss0
        views = []
        sc = bpy.context.scene

        A = self._assign
        A(self.file_out, "base_path", self.stage)
        A(self.file_out.file_slots[0], "path", "idx_")
        A(sc.render, "filepath", self.stage_rgb)
        for v in plan["views"]:
            stem = v["key"].replace(":", "_")
            self.set_camera(v)
            staging.clear(self.stage)
            tr = time.time()
            bpy.ops.render.render(write_still=True)
            t_render = time.time() - tr
            tp = time.time()
            if not os.path.exists(self.stage_rgb):
                raise RuntimeError(f"RGB image for {stem} was not written")
            exr_stage = staging.take(self.stage, "idx_*.exr")
            idx, dev = self.read_index(exr_stage)
            if idx.min() < 0 or idx.max() > 65535:
                raise RuntimeError(f"index pass out of range [{idx.min()}, {idx.max()}]")
            png = staging.place(self.stage_rgb, os.path.join(out_dir, f"{stem}.png"))
            exr_path = staging.place(exr_stage, os.path.join(out_dir, f"{stem}_index.exr"))
            idx_png = os.path.join(out_dir, f"{stem}_index.png")
            with staging.atomic_path(idx_png) as tmp_png:
                imgio.write_png16(tmp_png, idx)
            vals, cnt = np.unique(idx, return_counts=True)
            views.append({"key": v["key"], "rgb": png, "index": exr_path, "index_png": idx_png,
                          "counts": {str(int(a)): int(b) for a, b in zip(vals, cnt)}, "total": int(idx.size),
                          "index_max_frac_dev": dev, "width": int(v["width"]), "height": int(v["height"]),
                          "render_s": round(t_render, 4), "post_s": round(time.time() - tp, 4)})
        blend = None
        if plan.get("save_blend"):
            tb = time.time()
            blend = plan["save_blend"]
            with staging.atomic_path(blend) as tmp_blend:
                bpy.data.libraries.write(tmp_blend, {sc}, fake_user=False, path_remap="ABSOLUTE", compress=True)
            T["blend_s"] = time.time() - tb
        T["total_s"] = time.time() - t0
        return {"ok": True, "views": views, "blend": blend,
                "timings": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in T.items()},
                "objects": info, "cache": {"assets": len(self.assets), "hits": self.hits, "misses": self.misses},
                "devices": self.devices}


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--req-fd", type=int, required=True)
    ap.add_argument("--resp-fd", type=int, required=True)
    ap.add_argument("--max-assets", type=int, default=300)
    a = ap.parse_args(argv)
    req = os.fdopen(a.req_fd, "r", encoding="utf-8")
    resp = os.fdopen(a.resp_fd, "w", encoding="utf-8")

    def send(obj: dict) -> None:
        resp.write(json.dumps(obj) + "\n")
        resp.flush()

    try:
        w = Worker(max_assets=a.max_assets)
    except Exception:
        send({"ready": False, "error": traceback.format_exc()})
        return
    send({"ready": True, "devices": w.devices, "blender": bpy.app.version_string, "warmup_s": round(w.warmup_s, 3),
          "pid": os.getpid()})
    for line in req:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        cmd = msg.get("cmd")
        if cmd == "quit":
            send({"ok": True, "bye": True})
            break
        if cmd == "ping":
            send({"ok": True, "pong": True, "cache": len(w.assets)})
            continue
        if cmd == "render":
            try:
                out = w.render(msg["plan"])
            except Exception:
                out = {"ok": False, "error": traceback.format_exc()}
            out["job"] = msg.get("job")
            send(out)
            continue
        send({"ok": False, "error": f"unknown cmd {cmd!r}", "job": msg.get("job")})


if __name__ == "__main__":
    main()
