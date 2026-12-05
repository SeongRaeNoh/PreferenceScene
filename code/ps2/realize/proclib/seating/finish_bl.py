from __future__ import annotations

CAT = "seating"


def finish(mesh_data, params=None, cat=CAT, weld=2e-5, recalc_normals=True):
    import bmesh
    import bpy

    md = mesh_data if isinstance(mesh_data, dict) else mesh_data.to_dict()
    V = [tuple(round(c, 4) for c in v) for v in md["V"]]
    idx, sizes = md["idx"], md["sizes"]
    faces, k = [], 0
    for n in sizes:
        faces.append(idx[k:k + n])
        k += n
    name = f"pl_{cat}"
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], faces)
    me.polygons.foreach_set("material_index", list(md["role"]))
    me.polygons.foreach_set("use_smooth", [bool(s) for s in md["smooth"]])
    uv = me.uv_layers.new(name="UVMap")
    flat = [c for p in md["uv"] for c in p]
    uv.data.foreach_set("uv", flat)
    for role in md["roles"]:
        mname = f"pl_{cat}_{role}"
        me.materials.append(bpy.data.materials.get(mname) or bpy.data.materials.new(mname))
    me.validate(clean_customdata=False)
    me.update()
    if recalc_normals:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.to_mesh(me)
        bm.free()
    ob = bpy.data.objects.new(name, me)
    coll = bpy.data.collections.new(name)
    coll.objects.link(ob)
    scene_coll = bpy.context.scene.collection
    scene_coll.children.link(coll)
    m = ob.modifiers.new("Weld", "WELD")
    m.merge_threshold = weld
    m.mode = "CONNECTED"
    wn = ob.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    wn.mode = "FACE_AREA"
    wn.keep_sharp = True
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    ob.modifiers.clear()
    old = ob.data
    ob.data = new
    bpy.data.meshes.remove(old)
    scene_coll.children.unlink(coll)
    return coll
