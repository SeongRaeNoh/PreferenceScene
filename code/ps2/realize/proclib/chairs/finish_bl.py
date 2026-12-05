from __future__ import annotations

CAT = "chairs"
BEVEL_W, BEVEL_SEG, BEVEL_ANGLE_DEG = 0.0012, 2, 40.0


def _as_dict(md):
    return md if isinstance(md, dict) else md.to_dict()


def finish(mesh_data, params=None):
    import math

    import bpy

    d = _as_dict(mesh_data)
    V, idx, sizes = d["V"], d["idx"], d["sizes"]
    faces, k = [], 0
    for n in sizes:
        faces.append(idx[k:k + n])
        k += n
    me = bpy.data.meshes.new(f"pl_{CAT}")
    me.from_pydata([tuple(v) for v in V], [], faces)
    uvl = me.uv_layers.new(name="UVMap")
    for li, (u, v) in enumerate(d["uv"]):
        uvl.data[li].uv = (u, v)
    roles = d["roles"]
    for r in roles:
        name = f"pl_{CAT}_{r}"
        mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        me.materials.append(mat)
    for i, poly in enumerate(me.polygons):
        poly.material_index = int(d["role"][i])
        poly.use_smooth = bool(d["smooth"][i])
    me.validate(clean_customdata=False)
    me.update()
    col = bpy.data.collections.new(f"pl_{CAT}")
    ob = bpy.data.objects.new(f"pl_{CAT}", me)
    col.objects.link(ob)
    if col.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(col)
    m = ob.modifiers.new("weld", "WELD")
    m.merge_threshold = 1e-5
    m = ob.modifiers.new("bevel", "BEVEL")
    m.width, m.segments, m.limit_method = BEVEL_W, BEVEL_SEG, "ANGLE"
    m.angle_limit = math.radians(BEVEL_ANGLE_DEG)
    m.harden_normals = False
    m = ob.modifiers.new("wnormal", "WEIGHTED_NORMAL")
    m.mode, m.keep_sharp = "FACE_AREA", True
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    new = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    ob.modifiers.clear()
    old = ob.data
    ob.data = new
    bpy.data.meshes.remove(old)
    return col
