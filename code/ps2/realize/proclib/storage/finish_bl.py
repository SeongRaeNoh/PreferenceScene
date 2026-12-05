from __future__ import annotations

import math

BEVEL_WIDTH = 0.001
BEVEL_SEGMENTS = 1
BEVEL_ANGLE = math.radians(40)


def _as_dict(mesh_data):
    return mesh_data.to_dict() if hasattr(mesh_data, "to_dict") else mesh_data


def finish(mesh_data, params, cat="storage", name=None, bevel=True):
    import bpy

    d = _as_dict(mesh_data)
    name = name or f"pl_{cat}"
    V = [tuple(v) for v in d["V"]]
    faces, k = [], 0
    for n in d["sizes"]:
        faces.append(tuple(d["idx"][k:k + n]))
        k += n
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], faces)
    uvl = me.uv_layers.new(name="UVMap")
    uv = d["uv"]
    for li, loop in enumerate(me.loops):
        uvl.data[li].uv = (uv[li][0], uv[li][1])
    for role in d["roles"]:
        mat = bpy.data.materials.get(f"pl_{cat}_{role}") or bpy.data.materials.new(f"pl_{cat}_{role}")
        me.materials.append(mat)
    for pi, poly in enumerate(me.polygons):
        poly.material_index = int(d["role"][pi])
        poly.use_smooth = bool(d["smooth"][pi])
    me.validate(clean_customdata=False)
    me.update()
    ob = bpy.data.objects.new(name, me)
    coll = bpy.data.collections.new(name)
    coll.objects.link(ob)
    if bevel:
        if ob.name not in bpy.context.scene.collection.all_objects:
            bpy.context.scene.collection.children.link(coll)
        mod = ob.modifiers.new("bevel", "BEVEL")
        mod.width = BEVEL_WIDTH
        mod.segments = BEVEL_SEGMENTS
        mod.limit_method = "ANGLE"
        mod.angle_limit = BEVEL_ANGLE
        mod.use_clamp_overlap = True
        dg = bpy.context.evaluated_depsgraph_get()
        me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        ob.modifiers.clear()
        ob.data = me2
        bpy.data.meshes.remove(me)
        bpy.context.scene.collection.children.unlink(coll)
    return coll
