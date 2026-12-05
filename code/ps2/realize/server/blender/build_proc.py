import argparse
import colorsys
import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

TEX_RES = 384
_img_cache = {}


def hsv_tint_pixels(px, tint):
    dh, ss, vs = tint
    rgb = px[..., :3]
    mx, mn = rgb.max(-1), rgb.min(-1)
    v = mx
    d = mx - mn
    s = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0)
    h = np.zeros_like(mx)
    m = d > 1e-6
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    rc = np.where(m, (mx - r) / np.maximum(d, 1e-6), 0)
    gc = np.where(m, (mx - g) / np.maximum(d, 1e-6), 0)
    bc = np.where(m, (mx - b) / np.maximum(d, 1e-6), 0)
    h = np.where(r == mx, bc - gc, np.where(g == mx, 2.0 + rc - bc, 4.0 + gc - rc))
    h = (h / 6.0) % 1.0
    h = np.where(m, h, 0)
    h = (h + dh) % 1.0
    s = np.clip(s * ss, 0, 1)
    v = v * vs
    i = np.floor(h * 6).astype(int) % 6
    f = h * 6 - np.floor(h * 6)
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    out = np.stack([np.choose(i, [v, q, p, p, t, v]), np.choose(i, [t, v, v, q, p, p]),
                    np.choose(i, [p, p, t, v, v, q])], -1)
    px[..., :3] = np.clip(out, 0, 1)
    return px


def pattern_pixels(pat, n=512):
    cols = [np.array(c[:3], float) for c in pat.get("cols", [[0.9, 0.9, 0.9], [0.3, 0.3, 0.3]])]
    n0 = len(cols)
    while len(cols) < 4:
        cols.append(cols[len(cols) % max(1, len(cols))])
    y, x = np.mgrid[0:n, 0:n] / n
    k = pat["kind"]
    idx = np.zeros((n, n), int)
    rng = np.random.default_rng(int(pat.get("seed", 0)))
    if k == "stripes":
        idx = (np.floor(x * pat.get("n", 8)) % 2).astype(int)
    elif k == "checker":
        m = pat.get("n", 4)
        idx = ((np.floor(x * m) + np.floor(y * m)) % 2).astype(int)
    elif k == "diamond":
        m = pat.get("n", 4)
        u, v = (x * m) % 1 - 0.5, (y * m) % 1 - 0.5
        idx = (np.abs(u) + np.abs(v) < 0.35).astype(int) + ((np.abs(u) + np.abs(v) < 0.15)).astype(int)
    elif k == "dots":
        m = pat.get("n", 6)
        u, v = (x * m) % 1 - 0.5, (y * m) % 1 - 0.5
        idx = (u * u + v * v < 0.06).astype(int)
    elif k == "grid":
        m = pat.get("n", 4)
        u, v = (x * m) % 1, (y * m) % 1
        idx = ((u < 0.04) | (v < 0.04)).astype(int)
    elif k == "herringbone":
        m = pat.get("n", 8)
        u, v = x * m, y * m
        col = np.floor(u).astype(int)
        par = col % 2
        sh = np.where(par == 0, u - np.floor(u) + v, (1 - (u - np.floor(u))) + v)
        idx = (np.floor(sh * 2) % 2).astype(int)
        idx = np.where((u - np.floor(u) < 0.03) | ((sh * 2) % 1 < 0.04), 2, idx)
    elif k == "mosaic":
        m = pat.get("n", 16)
        cells = rng.integers(0, len(cols) - 1, (m, m))
        idx = cells[(y * m).astype(int) % m, (x * m).astype(int) % m]
        idx = np.where(((x * m) % 1 < 0.08) | ((y * m) % 1 < 0.08), len(cols) - 1, idx)
    elif k == "encaustic":
        m = pat.get("n", 4)
        u, v = (x * m) % 1 - 0.5, (y * m) % 1 - 0.5
        r = np.sqrt(u * u + v * v)
        a = np.arctan2(v, u)
        petal = r < 0.22 + 0.12 * np.cos(4 * a)
        idx = np.where(petal, 1, 0) + np.where(r < 0.1, 1, 0)
        idx = np.where((np.abs(u) > 0.46) | (np.abs(v) > 0.46), 3, idx)
    elif k == "weave":
        m = pat.get("n", 8)
        u, v = x * m, y * m
        cu, cv = np.floor(u), np.floor(v)
        fu, fv = u - cu, v - cv
        s = np.where(((cu + cv) % 2) == 0, fv, fu)
        t = (s * pat.get("strands", 3)) % 1
        idx = np.where(t < 0.16, 2, np.where(t < 0.58, 0, 1))
        idx = np.where((rng.random((n, n)) < 0.06) & (idx < 2), 1 - idx, idx)
    elif k == "carpet_tile":
        m = pat.get("n", 4)
        u, v = x * m, y * m
        cu, cv = np.floor(u), np.floor(v)
        fu, fv = u - cu, v - cv
        s = np.where(((cu + cv) % 2) == 0, fv, fu)
        idx = ((s * pat.get("stripes", 10)) % 1 < 0.5).astype(int)
        idx = np.where((fu < 0.012) | (fv < 0.012), 2, idx)
    elif k == "foam":
        m = pat.get("n", 4)
        cells = rng.integers(0, len(cols), (m, m))
        idx = cells[(y * m).astype(int) % m, (x * m).astype(int) % m]
    elif k == "swatch":
        idx = np.minimum(np.floor(x * n0).astype(int), n0 - 1)
    elif k == "botanical":
        m = int(pat.get("n", 2))
        c0, c1 = cols[0], cols[1]
        flw = cols[2] if n0 >= 3 else 0.5 * (c0 + c1)
        ctr = cols[3] if n0 >= 4 else 0.7 * c1
        row = np.floor(y * m)
        u = (x * m + 0.5 * (row % 2)) % 1
        v = (y * m) % 1
        img = np.broadcast_to(c0, (n, n, 3)).copy()
        for cx, cy, ang, ln, wd in ((0.50, 0.50, 1.1, 0.32, 0.07), (0.50, 0.50, 2.2, 0.28, 0.06),
                                    (0.50, 0.50, -0.4, 0.26, 0.06), (0.10, 0.15, 0.6, 0.22, 0.05),
                                    (0.85, 0.80, 3.6, 0.22, 0.05), (0.80, 0.05, 2.0, 0.20, 0.045)):
            du, dv = (u - cx + 0.5) % 1 - 0.5, (v - cy + 0.5) % 1 - 0.5
            a = du * np.cos(ang) + dv * np.sin(ang)
            b = -du * np.sin(ang) + dv * np.cos(ang)
            t = a / ln
            leaf = (t > 0) & (t < 1) & (np.abs(b) < wd * np.sin(np.pi * np.clip(t, 0, 1)) ** 0.8)
            img = np.where(leaf[..., None], c1, img)
            vein = leaf & (np.abs(b) < 0.005) & (t < 0.9)
            img = np.where(vein[..., None], 0.6 * c1 + 0.4 * c0, img)
        for cx, cy, R in ((0.22, 0.78, 0.09), (0.78, 0.30, 0.075), (0.30, 0.20, 0.05)):
            du, dv = (u - cx + 0.5) % 1 - 0.5, (v - cy + 0.5) % 1 - 0.5
            r = np.sqrt(du * du + dv * dv)
            th = np.arctan2(dv, du)
            img = np.where((r < R * (0.55 + 0.45 * np.abs(np.cos(2.5 * th))))[..., None], flw, img)
            img = np.where((r < 0.28 * R)[..., None], ctr, img)
        return np.concatenate([img, np.ones((n, n, 1))], -1)
    elif k == "damask":
        m = int(pat.get("n", 1))
        c0, c1 = cols[0], cols[1]
        mot = 0.72 * c1 + 0.28 * c0
        u, v = (x * m) % 1, (y * m) % 1
        img = np.broadcast_to(c0, (n, n, 3)).copy()
        for cx, cy, sc in ((0.5, 0.5, 1.0), (0.0, 0.0, 1.0)):
            du = np.abs((u - cx + 0.5) % 1 - 0.5) / sc
            dv = ((v - cy + 0.5) % 1 - 0.5) / sc
            t = np.clip((dv + 0.40) / 0.80, 0, 1)
            inside = (dv > -0.40) & (dv < 0.40)
            wd = 0.20 * np.sin(np.pi * t) ** 0.75 * (1 + 0.30 * np.cos(2.4 * np.pi * t))
            body = inside & (du < wd)
            ring = body & (du > wd - 0.018)
            inner = inside & (du < 0.62 * wd) & (t > 0.12) & (t < 0.9)
            img = np.where(body[..., None], mot, img)
            img = np.where((inner & ~ring)[..., None], c0, img)

            stem = (du < 0.010) & (t > 0.22) & (t < 0.78)
            la = (du - 0.055) / 0.05
            lb = (t - 0.42) / 0.16
            leaf = (la * la + lb * lb < 1.0) & ~(((du - 0.075) / 0.03) ** 2 + ((t - 0.47) / 0.08) ** 2 < 1.0)
            bud = (du / 0.035) ** 2 + ((t - 0.74) / 0.07) ** 2 < 1.0
            base = (du / 0.06) ** 2 + ((t - 0.24) / 0.035) ** 2 < 1.0
            img = np.where((inner & (stem | leaf | bud | base))[..., None], mot, img)

            sa = (du - wd - 0.05) / 0.035
            sb = (t - 0.62) / 0.10
            curl = (sa * sa + sb * sb < 1.0) & ~(((du - wd - 0.06) / 0.018) ** 2 + ((t - 0.64) / 0.05) ** 2 < 1.0)
            img = np.where((inside & curl)[..., None], mot, img)
        for cx, cy in ((0.0, 0.5), (0.5, 0.0)):
            du, dv = (u - cx + 0.5) % 1 - 0.5, (v - cy + 0.5) % 1 - 0.5
            r = np.sqrt(du * du + dv * dv)
            th = np.arctan2(dv, du)
            img = np.where((r < 0.055 * (0.35 + 0.65 * np.abs(np.cos(2 * th))))[..., None], mot, img)
        return np.concatenate([img, np.ones((n, n, 1))], -1)
    elif k in ("mural", "fresco"):

        img = np.zeros((n, n, 3))
        top, mid, low, acc = cols[0], cols[1], cols[2], cols[3]
        t = y[..., None]
        img[:] = top * t + mid * (1 - t)
        h1 = 0.30 + 0.08 * np.sin(x * 6.3 * 1.5 + 0.5)
        h2 = 0.18 + 0.06 * np.sin(x * 6.3 * 2.3 + 2.0)
        img = np.where((y < h1)[..., None], low * 0.85 + mid * 0.15, img)
        img = np.where((y < h2)[..., None], low * 0.65, img)
        if k == "mural":
            sun = (x - 0.75) ** 2 + (y - 0.75) ** 2 < 0.008
            img = np.where(sun[..., None], acc, img)
            for cx, cy in ((0.25, 0.8), (0.45, 0.7)):
                cl = ((x - cx) / 2.0) ** 2 + (y - cy) ** 2 < 0.002
                img = np.where(cl[..., None], np.ones(3) * 0.97, img)
        else:
            arch = ((np.abs(((x * 3) % 1) - 0.5) < 0.3) & (y > 0.35) & (y < 0.75)) | \
                   ((((x * 3) % 1 - 0.5) ** 2 + (y - 0.75) ** 2 < 0.09) & (y >= 0.75))
            img = np.where(arch[..., None], acc * 0.9 + top * 0.1, img)
        return np.concatenate([img, np.ones((n, n, 1))], -1)
    pal = np.stack(cols)
    img = pal[np.clip(idx, 0, len(cols) - 1)]
    return np.concatenate([img, np.ones((n, n, 1))], -1)


def srgb_to_lin(c):
    return [((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c]


def make_image(name, px, out_dir):
    n = px.shape[0]
    img = bpy.data.images.new(name, n, n, alpha=False)
    img.pixels.foreach_set(np.ascontiguousarray(px, dtype=np.float32).ravel())
    p = os.path.join(out_dir, "_tex", name + ".jpg")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    img.filepath_raw = p
    img.file_format = "JPEG"
    img.save()
    return img


def acg_image(acg_root, aid, kind, tint=None, mul=None, res=None):
    res = int(res or TEX_RES)
    key = (aid, kind, tuple(tint) if tint else None, tuple(mul) if mul else None) + ((res,) if res != TEX_RES else ())
    if key in _img_cache:
        return _img_cache[key]


    fid = aid.split(":", 1)[1] if aid.startswith("acg:") else aid
    p = os.path.join(acg_root, fid, f"{fid}_2K-JPG_{kind}.jpg")
    if not os.path.exists(p):
        return None
    src = bpy.data.images.load(p, check_existing=False)
    src.scale(res, res)
    px = np.empty(res * res * 4, np.float32)
    src.pixels.foreach_get(px)
    if tint and kind == "Color":
        px = hsv_tint_pixels(px.reshape(res, res, 4), tint).ravel()
    if mul and kind == "Color":
        q = px.reshape(-1, 4)
        lin = np.where(q[:, :3] <= 0.04045, q[:, :3] / 12.92, ((q[:, :3] + 0.055) / 1.055) ** 2.4)
        lum = lin @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        rel = lum / max(float(lum.mean()), 1e-4)
        tl = np.array([c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in mul], np.float32)
        out = np.clip(rel[:, None] * tl[None, :], 0.0, 1.0)
        q[:, :3] = np.where(out <= 0.0031308, out * 12.92, 1.055 * out ** (1 / 2.4) - 0.055)
        px = q.ravel()


    img = bpy.data.images.new(f"{fid}_{kind}_{abs(hash(key)) % 10**8}", res, res, alpha=False,
                              is_data=(kind != "Color"))
    img.pixels.foreach_set(px)
    img.pack()
    bpy.data.images.remove(src)
    _img_cache[key] = img
    return img


def make_material(key, md, acg_root, out_dir, uidh):
    m = bpy.data.materials.new(f"{uidh}_{key}")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = float(md.get("rough", 0.5))
    b.inputs["Metallic"].default_value = float(md.get("metal", 0.0))
    rgb = md.get("rgb", [0.8, 0.8, 0.8])
    b.inputs["Base Color"].default_value = (*srgb_to_lin(rgb), 1.0)
    if md.get("acg") or md.get("pat"):
        if (md.get("pat") or {}).get("kind") == "image":


            import base64
            rough = nrm = col = None
            try:
                p = os.path.join(out_dir, "_tex", f"{uidh}_{key}_img.jpg")
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "wb") as fh:
                    fh.write(base64.b64decode(md["pat"]["jpg"]))
                col = bpy.data.images.load(p, check_existing=False)
                col.pack()
            except Exception as e:
                print(f"build_proc: image cover of {uidh}_{key} not loaded: {type(e).__name__}: {e}")
                col = None
        elif md.get("acg"):
            col = acg_image(acg_root, md["acg"], "Color", md.get("tint"), md.get("mul"), md.get("res"))
            rough = acg_image(acg_root, md["acg"], "Roughness")
            nrm = acg_image(acg_root, md["acg"], "NormalGL")
        else:
            col = make_image(f"{uidh}_{key}_pat", pattern_pixels(md["pat"]), out_dir)
            rough = nrm = None
        if col is not None:
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = col
            nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        if rough is not None and "rough" not in md:
            if rough.colorspace_settings.name != "Non-Color":
                rough.colorspace_settings.name = "Non-Color"
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = rough
            nt.links.new(t.outputs["Color"], b.inputs["Roughness"])
        if nrm is not None:
            if nrm.colorspace_settings.name != "Non-Color":
                nrm.colorspace_settings.name = "Non-Color"
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = nrm
            nmn = nt.nodes.new("ShaderNodeNormalMap")
            nmn.inputs["Strength"].default_value = 0.8
            nt.links.new(t.outputs["Color"], nmn.inputs["Color"])
            nt.links.new(nmn.outputs["Normal"], b.inputs["Normal"])
    if md.get("emit", 0) > 0:
        ec = md.get("emit_rgb", rgb)
        b.inputs["Emission Color"].default_value = (*srgb_to_lin(ec), 1.0)
        b.inputs["Emission Strength"].default_value = float(md["emit"])
    if md.get("trans", 0) > 0:
        b.inputs["Transmission Weight"].default_value = float(md["trans"])
        b.inputs["IOR"].default_value = 1.45
    return m


def add_part(bm, part, mat_index, uvl, tile_of):
    p = part["p"]
    c = Vector(part["c"])
    if p == "rbox" or part.get("sm"):
        return add_part_v6(bm, part, mat_index, uvl, tile_of)
    if p == "box":
        geom = bmesh.ops.create_cube(bm, size=1.0)
        verts = geom["verts"]
        S = Matrix.Diagonal((*part["s"], 1.0))
        R = Matrix.Rotation(part.get("rz", 0.0), 4, "Z")
        bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ R @ S, verts=verts)
    elif p == "cyl":
        r2 = part.get("r2")
        geom = bmesh.ops.create_cone(bm, cap_ends=True, segments=int(part.get("n", 24)), radius1=part["r"],
                                     radius2=part["r"] if r2 is None else r2, depth=part["h"])
        verts = geom["verts"]
        ax = part.get("ax", "z")
        R = Matrix.Identity(4) if ax == "z" else (Matrix.Rotation(math.pi / 2, 4, "Y") if ax == "x"
                                                  else Matrix.Rotation(math.pi / 2, 4, "X"))
        bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ R, verts=verts)
    elif p == "sph":
        geom = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=part["r"])
        verts = geom["verts"]
        sc = part.get("sc", [1, 1, 1])
        bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*sc, 1.0)), verts=verts)
    elif p == "arch":
        n = int(part.get("n", 24))
        ro, ri, hd = part["r"], part["ri"], part["h"]
        verts = []
        ring = []
        for i in range(n + 1):
            a = math.pi * i / n
            row = []
            for rr in (ro, ri):
                for yy in (-hd / 2, hd / 2):
                    row.append(bm.verts.new((c.x + rr * math.cos(a), c.y + yy, c.z + rr * math.sin(a))))
            ring.append(row)
            verts += row
        for i in range(n):
            a, b2 = ring[i], ring[i + 1]
            for q in ((0, 1, 3, 2), (0, 2, 2, 0)):
                pass
            for (i0, i1) in ((0, 1), (2, 3), (0, 2), (1, 3)):
                bm.faces.new((a[i0], a[i1], b2[i1], b2[i0]))
        for row in (ring[0], ring[-1]):
            bm.faces.new((row[0], row[1], row[3], row[2]))
    else:
        raise ValueError(f"unknown part {p}")
    vs = set(verts)
    tw, th = tile_of
    for f in bm.faces:
        if not all(v in vs for v in f.verts):
            continue
        f.material_index = mat_index
        n = f.normal
        ax = max(range(3), key=lambda k: abs(n[k]))
        for loop in f.loops:
            co = loop.vert.co
            if ax == 0:
                u, v = co.y, co.z
            elif ax == 1:
                u, v = co.x, co.z
            else:
                u, v = co.x, co.y
            loop[uvl].uv = (u / tw, v / th)


def add_part_v6(bm, part, mat_index, uvl, tile_of):
    p = part["p"]
    c = Vector(part["c"])
    before = set(bm.faces)
    if p in ("rbox", "box"):
        geom = bmesh.ops.create_cube(bm, size=1.0)
        verts = geom["verts"]
        S = Matrix.Diagonal((*part["s"], 1.0))
        R = Matrix.Rotation(part.get("rz", 0.0), 4, "Z")
        bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ R @ S, verts=verts)
        if p == "rbox":
            r = min(float(part.get("r", 0.04)), 0.49 * min(part["s"]))
            edges = list({e for v in verts for e in v.link_edges})
            bmesh.ops.bevel(bm, geom=list(verts) + edges, offset=r, offset_type="OFFSET",
                            segments=int(part.get("seg", 3)), profile=0.5, affect="EDGES", clamp_overlap=True)
    elif p == "sph":
        geom = bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=18, radius=part["r"])
        sc = part.get("sc", [1, 1, 1])
        bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ Matrix.Diagonal((*sc, 1.0)), verts=geom["verts"])
    elif p == "cyl":
        r2 = part.get("r2")
        geom = bmesh.ops.create_cone(bm, cap_ends=True, segments=int(part.get("n", 32)), radius1=part["r"],
                                     radius2=part["r"] if r2 is None else r2, depth=part["h"])
        ax = part.get("ax", "z")
        R = Matrix.Identity(4) if ax == "z" else (Matrix.Rotation(math.pi / 2, 4, "Y") if ax == "x"
                                                  else Matrix.Rotation(math.pi / 2, 4, "X"))
        bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ R, verts=geom["verts"])
    else:
        raise ValueError(f"unknown v6 part {p}")
    tw, th = tile_of
    bm.normal_update()
    for f in bm.faces:
        if f in before:
            continue
        f.material_index = mat_index
        f.smooth = bool(p == "rbox" or part.get("sm"))
        n = f.normal
        ax = max(range(3), key=lambda k: abs(n[k]))
        for loop in f.loops:
            co = loop.vert.co
            u, v = (co.y, co.z) if ax == 0 else ((co.x, co.z) if ax == 1 else (co.x, co.y))
            loop[uvl].uv = (u / tw, v / th)


def build_one(spec, out_dir, acg_root):
    uid = spec["uid"]
    uidh = uid.split(":", 1)[1]
    proc = spec["proc"]
    if proc.get("gen") not in (None, "placeholder"):
        here = os.path.dirname(os.path.abspath(__file__))
        if here not in sys.path:
            sys.path.insert(0, here)
        import proclib_glb
        return proclib_glb.build_one(spec, out_dir, acg_root, make_material)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    me = bpy.data.meshes.new(uidh)
    ob = bpy.data.objects.new(uidh, me)
    bpy.context.scene.collection.objects.link(ob)
    keys = list(proc["mats"].keys())
    for k in keys:
        ob.data.materials.append(make_material(k, proc["mats"][k], acg_root, out_dir, uidh))
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    for part in proc["parts"]:
        md = proc["mats"][part["m"]]
        tile = md.get("tile") or (md.get("pat") or {}).get("tile") or [1.0, 1.0]
        add_part(bm, part, keys.index(part["m"]), uvl, tile)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    P = np.array([v.co[:] for v in me.vertices])
    mn, mx = P.min(0), P.max(0)
    shift = Vector((-(mn[0] + mx[0]) / 2, -(mn[1] + mx[1]) / 2, -mn[2]))
    me.transform(Matrix.Translation(shift))
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    glb = f"{uidh}.glb"
    bpy.ops.export_scene.gltf(filepath=os.path.join(out_dir, glb), export_format="GLB", use_selection=True,
                              export_image_format="JPEG", export_jpeg_quality=88, export_materials="EXPORT",
                              export_apply=True, export_yup=True)
    size = [float(x) for x in (mx - mn)]
    return {"uid": uid, "glb": glb, "size": [round(s, 5) for s in size], "type": spec.get("type", "proc")}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--specs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--acg-root", required=True)
    a = ap.parse_args(argv)
    specs = json.load(open(a.specs))
    rows = []
    for s in specs:
        rows.append(build_one(s, a.out, a.acg_root))
    with open(os.path.join(a.out, "proc_table.jsonl"), "a") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    print(f"built {len(rows)} procedural assets")


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    main()
