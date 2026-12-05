from __future__ import annotations

import io
import json
import math
import struct
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

RUG_THICK = 0.012
RUG_SHAPES = ("rect", "rrect", "round", "oval")
BORDER_FRAC = 0.07
BORDER_MIN, BORDER_MAX = 0.06, 0.18
RRECT_RADIUS_FRAC = 0.12
OUTLINE_SEGMENTS = 64
MAT_PREFIX = "acg:"


@dataclass
class MeshData:

    verts: np.ndarray
    faces: np.ndarray
    uv: np.ndarray
    face_mat: np.ndarray
    materials: tuple[str, ...]
    normals: np.ndarray | None = None

    def __post_init__(self) -> None:
        self.verts = np.asarray(self.verts, dtype=np.float64).reshape(-1, 3)
        self.faces = np.asarray(self.faces, dtype=np.int64).reshape(-1, 3)
        self.uv = np.asarray(self.uv, dtype=np.float64).reshape(-1, 2)
        self.face_mat = np.asarray(self.face_mat, dtype=np.int64).reshape(-1)
        if self.normals is None:
            self.normals = vertex_normals(self.verts, self.faces)

    @property
    def bbox(self) -> tuple[np.ndarray, np.ndarray]:
        return self.verts.min(0), self.verts.max(0)

    @property
    def dims(self) -> tuple[float, float, float]:
        lo, hi = self.bbox
        return tuple(float(v) for v in hi - lo)

    def area_by_material(self) -> dict[str, float]:
        t = self.verts[self.faces]
        a = 0.5 * np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
        return {m: float(a[self.face_mat == i].sum()) for i, m in enumerate(self.materials)}

    @staticmethod
    def concat(parts: Sequence[MeshData]) -> MeshData:
        mats: list[str] = []
        V, F, U, M, N = [], [], [], [], []
        off = 0
        for p in parts:
            remap = []
            for m in p.materials:
                if m not in mats:
                    mats.append(m)
                remap.append(mats.index(m))
            V.append(p.verts)
            F.append(p.faces + off)
            U.append(p.uv)
            M.append(np.asarray(remap, dtype=np.int64)[p.face_mat])
            N.append(p.normals)
            off += len(p.verts)
        return MeshData(np.concatenate(V), np.concatenate(F), np.concatenate(U), np.concatenate(M), tuple(mats),
                        np.concatenate(N))


def vertex_normals(v: np.ndarray, f: np.ndarray) -> np.ndarray:
    n = np.zeros_like(v)
    t = v[f]
    fn = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    for k in range(3):
        np.add.at(n, f[:, k], fn)
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    return np.where(ln > 1e-12, n / np.maximum(ln, 1e-12), np.array([0.0, 0.0, 1.0]))


def _ccw(pts: np.ndarray) -> np.ndarray:
    x, y = pts[:, 0], pts[:, 1]
    a = 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))
    return pts if a >= 0 else pts[::-1]


@dataclass(frozen=True)
class RugDesign:

    field: str
    shape: str = "rect"
    border: str | None = None

    def __post_init__(self) -> None:
        if self.shape not in RUG_SHAPES:
            raise ValueError(f"rug shape {self.shape!r} not in {RUG_SHAPES}")
        for m in (self.field, self.border):
            if m is not None and (not m.startswith(MAT_PREFIX) or "." in m[len(MAT_PREFIX):]):
                raise ValueError(f"rug material {m!r} must be a plain acg: material id")

    @property
    def id(self) -> str:
        if self.shape == "rect" and self.border is None:
            return self.field
        s = f"{self.field}.{self.shape}"
        if self.border:
            s += f".border-{self.border[len(MAT_PREFIX):]}"
        return s

    @property
    def is_plain(self) -> bool:
        return self.shape == "rect" and self.border is None


def parse_rug_id(mat_id: str) -> RugDesign:
    if not mat_id.startswith(MAT_PREFIX):
        raise ValueError(f"not an acg: rug id: {mat_id!r}")
    base, *rest = mat_id[len(MAT_PREFIX):].split(".")
    shape, border = "rect", None
    for tok in rest:
        if tok in RUG_SHAPES:
            shape = tok
        elif tok.startswith("border-") and len(tok) > 7:
            border = MAT_PREFIX + tok[7:]
        else:
            raise ValueError(f"unknown rug-id token {tok!r} in {mat_id!r}")
    return RugDesign(MAT_PREFIX + base, shape, border)


def is_rug_design_id(mat_id: str) -> bool:
    try:
        return not parse_rug_id(mat_id).is_plain
    except ValueError:
        return False


def rug_field_material(mat_id: str) -> str:
    try:
        return parse_rug_id(mat_id).field
    except ValueError:
        return mat_id


def border_width(w: float, d: float) -> float:
    return float(np.clip(BORDER_FRAC * min(w, d), BORDER_MIN, BORDER_MAX))


def rug_outline(shape: str, w: float, d: float, inset: float = 0.0, n: int = OUTLINE_SEGMENTS) -> np.ndarray:
    if shape not in RUG_SHAPES:
        raise ValueError(shape)
    if shape == "rect":
        hx, hy = w / 2 - inset, d / 2 - inset
        return np.array([(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)], dtype=np.float64)
    t = np.linspace(0.0, 2 * math.pi, n, endpoint=False)
    if shape == "round":
        r = min(w, d) / 2 - inset
        return np.stack([r * np.cos(t), r * np.sin(t)], -1)
    if shape == "oval":
        return np.stack([(w / 2 - inset) * np.cos(t), (d / 2 - inset) * np.sin(t)], -1)

    r0 = RRECT_RADIUS_FRAC * min(w, d)
    hx, hy = w / 2 - inset, d / 2 - inset
    r = max(min(r0 - inset, hx, hy), 0.0) if r0 > inset else 0.0
    q = max(n // 4, 2)
    pts = []
    for cx, cy, a0 in ((hx - r, -hy + r, -math.pi / 2), (hx - r, hy - r, 0.0), (-hx + r, hy - r, math.pi / 2),
                       (-hx + r, -hy + r, math.pi)):
        for a in np.linspace(a0, a0 + math.pi / 2, q):
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    out = np.asarray(pts)
    keep = np.ones(len(out), bool)
    keep[1:] = np.linalg.norm(np.diff(out, axis=0), axis=1) > 1e-9
    return out[keep]


def polygon_area(outline: np.ndarray) -> float:
    x, y = outline[:, 0], outline[:, 1]
    return 0.5 * abs(float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)))


def rug_top_areas(design: RugDesign | str, w: float, d: float) -> tuple[float, float]:
    dz = parse_rug_id(design) if isinstance(design, str) else design
    outer = polygon_area(rug_outline(dz.shape, w, d))
    if dz.border is None:
        return outer, 0.0
    inner = polygon_area(rug_outline(dz.shape, w, d, inset=border_width(w, d)))
    return inner, outer - inner


RUG_SHAPE_WORDS: Mapping[str, str] = {"rect": "rectangular", "rrect": "rounded-rectangle", "round": "round",
                                      "oval": "oval"}


def _place(outline: np.ndarray, x: float, y: float, yaw: float) -> list[list[float]]:
    c, s = math.cos(yaw), math.sin(yaw)
    pts = np.stack([x + c * outline[:, 0] - s * outline[:, 1], y + s * outline[:, 0] + c * outline[:, 1]], -1)
    return [[float(a), float(b)] for a, b in _ccw(pts)]


def rug_prisms(design: RugDesign | str, pose: Any, thickness: float | None = None) -> list[dict[str, Any]]:
    d = parse_rug_id(design) if isinstance(design, str) else design
    w, dd = float(pose.size[0]), float(pose.size[1])
    th = min(max(float(pose.size[2]) if thickness is None else thickness, 0.006), RUG_THICK)
    z0 = float(pose.z) + 0.0005
    outer = rug_outline(d.shape, w, dd)
    if d.border is None:
        return [_prism("rug", _place(outer, pose.x, pose.y, pose.yaw), z0, z0 + th, "rug")]
    bw = border_width(w, dd)
    inner = rug_outline(d.shape, w, dd, inset=bw)
    return [_prism("rug_border", _place(outer, pose.x, pose.y, pose.yaw), z0, z0 + th, "rug_border"),
            _prism("rug", _place(inner, pose.x, pose.y, pose.yaw), z0, z0 + th + 0.001, "rug")]


def _prism(name: str, poly: list[list[float]], z0: float, z1: float, mat: str) -> dict[str, Any]:
    return {"name": name, "polygon": poly, "z0": z0, "z1": z1, "part": "rug", "group": "rug", "eid": "rug",
            "mat": mat, "top_mat": None, "bottom_mat": None, "side_mats": None}


def _cap(outline: np.ndarray, z: float, up: bool) -> tuple[np.ndarray, np.ndarray]:
    k = len(outline)
    c = outline.mean(0)
    v = np.concatenate([[[c[0], c[1], z]], np.c_[outline, np.full(k, z)]])
    f = np.array([[0, 1 + i, 1 + (i + 1) % k] for i in range(k)])
    return v, (f if up else f[:, [0, 2, 1]])


def _ring(outer: np.ndarray, inner: np.ndarray, z: float) -> tuple[np.ndarray, np.ndarray]:
    k = len(outer)
    v = np.concatenate([np.c_[outer, np.full(k, z)], np.c_[inner, np.full(k, z)]])
    f = []
    for i in range(k):
        j = (i + 1) % k
        f += [[i, j, k + j], [i, k + j, k + i]]
    return v, np.asarray(f)


def _sides(outline: np.ndarray, z0: float, z1: float) -> tuple[np.ndarray, np.ndarray]:
    k = len(outline)
    v = np.concatenate([np.c_[outline, np.full(k, z0)], np.c_[outline, np.full(k, z1)]])
    f = []
    for i in range(k):
        j = (i + 1) % k
        f += [[i, j, k + j], [i, k + j, k + i]]
    return v, np.asarray(f)


def rug_mesh(design: RugDesign | str, w: float, d: float, thickness: float = RUG_THICK,
             tile_m: tuple[float, float] = (1.0, 1.0), border_tile_m: tuple[float, float] = (1.0, 1.0)) -> MeshData:
    dz = parse_rug_id(design) if isinstance(design, str) else design
    outer = _ccw(rug_outline(dz.shape, w, d))
    parts: list[MeshData] = []

    def md(v, f, mat, tile):
        return MeshData(v, f, v[:, :2] / np.asarray(tile), np.zeros(len(f), np.int64), (mat,))

    if dz.border is None:
        for v, f in (_cap(outer, thickness, True), _cap(outer, 0.0, False), _sides(outer, 0.0, thickness)):
            parts.append(md(v, f, "rug", tile_m))
        return MeshData.concat(parts)
    bw = border_width(w, d)
    if dz.shape == "rect":
        inner = _ccw(rug_outline("rect", w, d, inset=bw))
    else:
        inner = _ccw(rug_outline(dz.shape, w, d, inset=bw, n=len(outer)))
        if len(inner) != len(outer):
            outer = _ccw(rug_outline(dz.shape, w, d, n=OUTLINE_SEGMENTS))
            inner = _ccw(rug_outline(dz.shape, w, d, inset=bw, n=OUTLINE_SEGMENTS))
            if len(inner) != len(outer):
                idx = np.linspace(0, len(inner) - 1, len(outer)).round().astype(int)
                inner = inner[idx]
    parts.append(md(*_cap(inner, thickness, True), "rug", tile_m))
    parts.append(md(*_ring(outer, inner, thickness), "rug_border", border_tile_m))
    parts.append(md(*_cap(outer, 0.0, False), "rug_border", border_tile_m))
    parts.append(md(*_sides(outer, 0.0, thickness), "rug_border", border_tile_m))
    return MeshData.concat(parts)


CURTAIN_STYLES = ("pair", "single")

CURTAIN_ROOMS = ("living", "bedroom", "dining", "office")
CURTAIN_DEFAULT = dict(width=2.0, height=2.45, panel_frac=0.27, fold_pitch=0.13, fold_depth=0.07,
                       wall_gap=0.09, rod_radius=0.012, hem=0.01)


@dataclass(frozen=True)
class CurtainDesign:

    fabric: str
    style: str = "pair"
    width: float = CURTAIN_DEFAULT["width"]
    height: float = CURTAIN_DEFAULT["height"]
    panel_frac: float = CURTAIN_DEFAULT["panel_frac"]

    def __post_init__(self) -> None:
        if self.style not in CURTAIN_STYLES:
            raise ValueError(self.style)
        if not self.fabric.startswith(MAT_PREFIX):
            raise ValueError(self.fabric)

    @property
    def uid(self) -> str:
        return f"proc:curtain.{self.style}.{self.fabric[len(MAT_PREFIX):]}"


def _panel(x0: float, x1: float, h: float, pitch: float, depth: float, wall_gap: float, hem: float,
           tile: tuple[float, float], nx_per_fold: int = 8, nz: int = 24) -> MeshData:
    width = x1 - x0
    n_folds = max(2, int(round(width / pitch)))
    nx = n_folds * nx_per_fold + 1
    xs = np.linspace(x0, x1, nx)
    zs = np.linspace(hem, h, nz)
    t = (xs - x0) / width * n_folds * 2 * math.pi
    X, Z = np.meshgrid(xs, zs)
    T = np.broadcast_to(t, X.shape)
    flare = 1.0 + 0.25 * (1.0 - (Z - hem) / max(h - hem, 1e-6))

    Y = -(0.5 * depth * flare * np.sin(T))
    v = np.stack([X, Y, Z], -1).reshape(-1, 3)

    dy = np.diff(Y, axis=1)
    dx = np.diff(X, axis=1)
    s = np.concatenate([np.zeros((nz, 1)), np.cumsum(np.hypot(dx, dy), axis=1)], 1)
    uv = np.stack([s / tile[0], (Z - hem) / tile[1]], -1).reshape(-1, 2)
    f = []
    for j in range(nz - 1):
        for i in range(nx - 1):
            a = j * nx + i
            f += [[a, a + 1, a + nx + 1], [a, a + nx + 1, a + nx]]
    v[:, 1] -= wall_gap
    return MeshData(v, np.asarray(f), uv, np.zeros(len(f), np.int64), ("fabric",))


def _cylinder_x(x0: float, x1: float, y: float, z: float, r: float, n: int = 16) -> MeshData:
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    ring = np.stack([np.zeros(n), r * np.cos(a), r * np.sin(a)], -1)
    v = np.concatenate([ring + [x0, y, z], ring + [x1, y, z], [[x0, y, z], [x1, y, z]]])
    f = []
    for i in range(n):
        j = (i + 1) % n
        f += [[i, n + i, n + j], [i, n + j, j], [2 * n, j, i], [2 * n + 1, n + i, n + j]]
    uv = np.zeros((len(v), 2))
    return MeshData(v, np.asarray(f), uv, np.zeros(len(f), np.int64), ("rod",))


def _cylinder_y(x: float, y0: float, y1: float, z: float, r: float, n: int = 10) -> MeshData:
    m = _cylinder_x(0.0, y1 - y0, 0.0, 0.0, r, n)
    v = m.verts[:, [1, 0, 2]] + np.array([x, y0, z])
    return MeshData(v, m.faces[:, [0, 2, 1]], m.uv, m.face_mat, m.materials)


def _sphere(c: Sequence[float], r: float, n: int = 10) -> MeshData:
    th = np.linspace(0, math.pi, n)
    ph = np.linspace(0, 2 * math.pi, 2 * n, endpoint=False)
    T, P = np.meshgrid(th, ph, indexing="ij")
    v = np.stack([r * np.sin(T) * np.cos(P), r * np.sin(T) * np.sin(P), r * np.cos(T)], -1).reshape(-1, 3) + c
    m = 2 * n
    f = []
    for i in range(n - 1):
        for j in range(m):
            a, b = i * m + j, i * m + (j + 1) % m
            f += [[a, b, b + m], [a, b + m, a + m]]
    return MeshData(v, np.asarray(f), np.zeros((len(v), 2)), np.zeros(len(f), np.int64), ("rod",))


def curtain_mesh(design: CurtainDesign, tile_m: tuple[float, float] = (1.0, 1.0)) -> MeshData:
    p = CURTAIN_DEFAULT
    W, H = design.width, design.height
    pw = design.panel_frac * W
    parts = [_panel(-W / 2, -W / 2 + pw, H, p["fold_pitch"], p["fold_depth"], p["wall_gap"], p["hem"], tile_m)]
    if design.style == "pair":
        parts.append(_panel(W / 2 - pw, W / 2, H, p["fold_pitch"], p["fold_depth"], p["wall_gap"], p["hem"], tile_m))
    y_rod = -p["wall_gap"]
    z_rod = H + p["rod_radius"]
    ext = 0.06
    parts.append(_cylinder_x(-W / 2 - ext, W / 2 + ext, y_rod, z_rod, p["rod_radius"]))
    for sx in (-1, 1):
        parts.append(_sphere((sx * (W / 2 + ext), y_rod, z_rod), 2.2 * p["rod_radius"]))

        parts.append(_cylinder_y(sx * (W / 2 - 0.04), y_rod, 0.0, z_rod, 0.6 * p["rod_radius"]))
    m = MeshData.concat(parts)
    lo, hi = m.bbox
    m.verts -= np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    return m


def curtain_pose_for_window(shell: Any, window_index: int, design: CurtainDesign | None = None,
                            stack_back: float = 0.25, top_gap: float = 0.12) -> dict[str, float]:
    win = shell.windows[window_index]
    poly = [tuple(map(float, p)) for p in shell.polygon]
    a, b = np.asarray(poly[win.wall]), np.asarray(poly[(win.wall + 1) % len(poly)])
    u = (b - a) / np.linalg.norm(b - a)
    inward = np.array([-u[1], u[0]])
    width = float(win.width + 2 * stack_back)
    top = min(float(win.sill + win.height + top_gap), float(shell.height) - 0.05)
    height = top - 0.01
    depth = CURTAIN_DEFAULT["fold_depth"] * 1.25 + 2.2 * 2 * CURTAIN_DEFAULT["rod_radius"]
    if design is not None:
        dm = curtain_mesh(CurtainDesign(design.fabric, design.style, width, height - 0.03, design.panel_frac))
        depth = dm.dims[1]
    centre = a + u * (win.offset + win.width / 2) + inward * (depth / 2 + 0.005)

    yaw = math.atan2(inward[0], -inward[1])
    return {"x": float(centre[0]), "y": float(centre[1]), "z": 0.0, "yaw": float(yaw),
            "size": (width, float(depth), float(height))}


@dataclass
class GLBMaterial:

    name: str
    base_color: tuple[float, float, float, float] = (0.8, 0.8, 0.8, 1.0)
    base_color_image: bytes | None = None
    normal_image: bytes | None = None
    roughness: float = 0.8
    metallic: float = 0.0
    double_sided: bool = True
    mime: str = "image/jpeg"
    extras: dict = field(default_factory=dict)


def _to_gltf(v: np.ndarray) -> np.ndarray:
    return np.stack([v[:, 0], v[:, 2], -v[:, 1]], -1)


def write_glb(path: str | Path | None, mesh: MeshData, materials: Mapping[str, GLBMaterial],
              extras: Mapping[str, Any] | None = None) -> bytes:
    blob = bytearray()
    views: list[dict] = []
    accs: list[dict] = []

    def add_view(data: bytes, target: int | None = None) -> int:
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data),
                      **({"target": target} if target else {})})
        blob.extend(data)
        return len(views) - 1

    def add_acc(arr: np.ndarray, ctype: int, typ: str, target: int | None, minmax: bool = False) -> int:
        bv = add_view(arr.tobytes(), target)
        a = {"bufferView": bv, "componentType": ctype, "count": int(arr.shape[0]), "type": typ}
        if minmax:
            a["min"] = [float(x) for x in arr.min(0)]
            a["max"] = [float(x) for x in arr.max(0)]
        accs.append(a)
        return len(accs) - 1

    pos = _to_gltf(mesh.verts).astype(np.float32)
    nrm = _to_gltf(mesh.normals).astype(np.float32)
    uv = mesh.uv.astype(np.float32).copy()
    uv[:, 1] = -uv[:, 1]
    a_pos = add_acc(pos, 5126, "VEC3", 34962, minmax=True)
    a_nrm = add_acc(nrm, 5126, "VEC3", 34962)
    a_uv = add_acc(uv, 5126, "VEC2", 34962)
    images, textures, mats, prims = [], [], [], []
    for slot_i, slot in enumerate(mesh.materials):
        faces = mesh.faces[mesh.face_mat == slot_i]
        if len(faces) == 0:
            continue
        m = materials.get(slot) or GLBMaterial(slot)
        pbr: dict[str, Any] = {"baseColorFactor": [float(x) for x in m.base_color],
                               "metallicFactor": float(m.metallic), "roughnessFactor": float(m.roughness)}
        md: dict[str, Any] = {"name": m.name, "pbrMetallicRoughness": pbr, "doubleSided": bool(m.double_sided)}
        if m.base_color_image is not None:
            images.append({"bufferView": add_view(m.base_color_image), "mimeType": m.mime})
            textures.append({"source": len(images) - 1, "sampler": 0})
            pbr["baseColorTexture"] = {"index": len(textures) - 1}
        if m.normal_image is not None:
            images.append({"bufferView": add_view(m.normal_image), "mimeType": m.mime})
            textures.append({"source": len(images) - 1, "sampler": 0})
            md["normalTexture"] = {"index": len(textures) - 1}
        if m.extras:
            md["extras"] = dict(m.extras)
        mats.append(md)
        a_idx = add_acc(faces.astype(np.uint32).reshape(-1, 1), 5125, "SCALAR", 34963)
        prims.append({"attributes": {"POSITION": a_pos, "NORMAL": a_nrm, "TEXCOORD_0": a_uv}, "indices": a_idx,
                      "material": len(mats) - 1, "mode": 4})
    while len(blob) % 4:
        blob.append(0)
    doc: dict[str, Any] = {
        "asset": {"version": "2.0", "generator": "facet.assets.procedural"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": "procedural"}],
        "meshes": [{"primitives": prims}], "materials": mats, "accessors": accs, "bufferViews": views,
        "buffers": [{"byteLength": len(blob)}],
    }
    if images:
        doc.update(images=images, textures=textures, samplers=[{"wrapS": 10497, "wrapT": 10497}])
    if extras:
        doc["asset"]["extras"] = dict(extras)
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    out = bytearray()
    out += struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(blob))
    out += struct.pack("<I4s", len(js), b"JSON") + js
    out += struct.pack("<I4s", len(blob), b"BIN\x00") + bytes(blob)
    if path is not None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(bytes(out))
    return bytes(out)


def jpeg_bytes(path: str | Path, max_side: int = 512, quality: int = 90) -> bytes:
    from PIL import Image

    with Image.open(path) as im:
        im = im.convert("RGB")
        if max(im.size) > max_side:
            s = max_side / max(im.size)
            im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=quality)
        return buf.getvalue()


def fabric_material(rec: Mapping[str, Any], root: str | Path, max_side: int = 512) -> GLBMaterial:
    d = Path(root) / rec["dir"]
    res = rec.get("resolution", "2K-JPG")
    maps = set(rec.get("maps", []))

    def mp(kind: str) -> Path | None:
        p = d / f"{rec['asset_id']}_{res}_{kind}.jpg"
        return p if kind in maps and p.exists() else None

    col, nrm = mp("Color"), mp("NormalGL")
    return GLBMaterial(name=str(rec["id"]), base_color=(1.0, 1.0, 1.0, 1.0),
                       base_color_image=jpeg_bytes(col, max_side) if col else None,
                       normal_image=jpeg_bytes(nrm, max_side) if nrm else None,
                       roughness=float(rec.get("roughness_mean", 0.8) or 0.8), metallic=0.0,
                       extras={"source_material": rec["id"]})


ROD_MATERIAL = GLBMaterial("rod_dark_bronze", base_color=(0.12, 0.10, 0.085, 1.0), roughness=0.35, metallic=1.0)


def curtain_rows(designs: Sequence[CurtainDesign], glb_dir: str = "procedural/curtain",
                 describe: Mapping[str, str] | None = None) -> list[dict[str, Any]]:
    rows = []
    for d in designs:
        m = curtain_mesh(d)
        w, dep, h = m.dims
        colour = (describe or {}).get(d.fabric, "")
        what = "a pair of" if d.style == "pair" else "a single"
        desc = f"{what} floor-length {colour + ' ' if colour else ''}fabric curtains on a metal rod".replace("  ", " ")
        rows.append({
            "uid": d.uid, "type": "curtain", "category_coarse": "decor", "placement": "wall", "rooms": ["all"],
            "description": desc, "sk_name": f"{d.style} curtain {d.fabric[len(MAT_PREFIX):]}",
            "size_w_m": round(w, 4), "size_d_m": round(dep, 4), "size_h_m": round(h, 4),
            "canon_rot_z": 0.0, "canon_scale": 1.0, "canon_offset": [0.0, 0.0, 0.0],
            "on_floor": False, "on_wall": True, "on_object": False, "on_ceiling": False,
            "pp_score": 3.0, "licence": "CC0-1.0", "source": "procedural", "fabric": d.fabric,
            "curtain_style": d.style, "glb_path": f"{glb_dir}/{d.uid.split(':', 1)[1]}.glb",
            "orient_status": "procedural", "thumb_type_rank": 0,
        })
    return rows


__all__ = ["MeshData", "RugDesign", "parse_rug_id", "is_rug_design_id", "rug_field_material", "rug_outline",
           "rug_top_areas", "polygon_area", "RUG_SHAPE_WORDS",
           "rug_prisms", "rug_mesh", "border_width", "CurtainDesign", "curtain_mesh", "curtain_pose_for_window",
           "curtain_rows", "GLBMaterial", "write_glb", "fabric_material", "jpeg_bytes", "ROD_MATERIAL",
           "RUG_SHAPES", "CURTAIN_STYLES", "CURTAIN_ROOMS"]
