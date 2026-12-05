from __future__ import annotations

import functools
import glob
import hashlib
import json
import os
from collections.abc import Sequence
from dataclasses import dataclass

from facet.core.schema import (
    RENDER_QUALITY,
    CamSpec,
    Layout,
    SceneSpec,
    pass_index,
)

from facet.assets.procedural import parse_rug_id, rug_field_material, rug_prisms

from . import cameras
from .catalog import CatalogError
from .geometry import WALL_T, ccw, hide_planes, interior_point, rug_prism, shell_prisms, walls

PLAN_VERSION = 2

_CODE_HASH_SKIP = {"bench.py", "testscene.py", "__init__.py"}


LOOK = {
    "view_transform": "AgX",
    "look": "AgX - Medium High Contrast",
    "exposure": 0.0,
    "backdrop_rgb": (6.0, 6.0, 6.0),
    "cut_emission": 2.5,
    "adaptive_threshold": 0.02,
    "max_bounces": 8,
    "diffuse_bounces": 4,
    "glossy_bounces": 4,
    "transmission_bounces": 8,
    "transparent_bounces": 16,
    "clamp_indirect": 10.0,
    "light_tree": True,
}

LAMP_TYPES = {
    "floor_lamp": (0.82, 45.0), "table_lamp": (0.72, 25.0), "desk_lamp": (0.8, 15.0),
    "wall_lamp": (0.6, 20.0), "ceiling_lamp": (0.3, 60.0),
}
LAMP_CCT_K = 2700.0
SURFACE_NORMAL_STRENGTH = {"wall": 0.4, "floor": 0.8, "rug": 0.8}


class PlanError(ValueError):
    pass


@dataclass(frozen=True)
class Plan:
    data: dict
    warnings: tuple[str, ...]

    @property
    def key(self) -> str:
        return self.data["render_key"]

    def with_output(self, out_dir: str, save_blend: str | None = None) -> Plan:
        return Plan({**self.data, "out_dir": out_dir, "save_blend": save_blend}, self.warnings)


def layout_hash(layout: Layout) -> str:
    d = layout.to_dict()

    def r(v):
        if isinstance(v, float):
            x = round(v, 6)
            return 0.0 if x == 0 else x
        if isinstance(v, dict):
            return {k: r(x) for k, x in v.items()}
        if isinstance(v, list):
            return [r(x) for x in v]
        return v

    return hashlib.sha256(json.dumps(r(d), sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@functools.lru_cache(maxsize=1)
def code_hash() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    h = hashlib.sha256()
    for f in sorted(glob.glob(os.path.join(here, "*.py"))):
        if os.path.basename(f) in _CODE_HASH_SKIP:
            continue
        h.update(os.path.basename(f).encode())
        with open(f, "rb") as fh:
            h.update(fh.read())
    return h.hexdigest()[:16]


def referenced_files(data: dict) -> list[str]:
    paths = {o["asset"]["glb"] for o in data["objects"]}
    for surf in data["surfaces"].values():
        if surf and surf.get("mat"):
            paths |= set(surf["mat"]["maps"].values())
    if data["world"].get("hdri"):
        paths.add(data["world"]["hdri"])
    return sorted(paths)


def file_stamps(paths: Sequence[str]) -> dict[str, list[int] | None]:
    out: dict[str, list[int] | None] = {}
    for p in paths:
        try:
            st = os.stat(p)
            out[p] = [st.st_size, st.st_mtime_ns]
        except OSError:
            out[p] = None
    return out


_KEY_SKIP = ("out_dir", "save_blend", "render_key")


def plan_key(data: dict) -> str:
    content = {k: v for k, v in data.items() if k not in _KEY_SKIP}
    blob = json.dumps({"plan": content, "files": file_stamps(referenced_files(data)), "code": code_hash()},
                      sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(blob.encode()).hexdigest()[:24]


def _surface(spec: SceneSpec, eid: str, catalog, warnings: list[str], strict: bool) -> dict | None:
    s = spec.surface(eid)
    if s is None:
        return None
    try:

        mat = catalog.material(rug_field_material(s.mat) if eid == "rug" else s.mat).to_dict()
    except CatalogError as e:
        if strict:
            raise PlanError(str(e)) from None
        warnings.append(f"surface {eid}: {e}; using a flat fallback material")
        mat = None
    return {"id": s.mat, "mat": mat, "tint": list(s.hsv_tint), "normal_strength": SURFACE_NORMAL_STRENGTH[eid]}


def _rug_design(mat_id: str):
    try:
        return parse_rug_id(mat_id)
    except ValueError:
        return None


def _border_surface(mat_id: str, tint, catalog, warnings: list[str], strict: bool) -> dict:
    try:
        mat = catalog.material(mat_id).to_dict()
    except CatalogError as e:
        if strict:
            raise PlanError(str(e)) from None
        warnings.append(f"rug border: {e}; using a flat fallback material")
        mat = None
    return {"id": mat_id, "mat": mat, "tint": list(tint), "normal_strength": SURFACE_NORMAL_STRENGTH["rug"]}


def _window_lights(spec: SceneSpec) -> list[dict]:
    shell = spec.room.shell
    ws = walls(shell)
    L = spec.lighting
    out = []
    for k, win in enumerate(shell.windows):
        wl = ws[win.wall]
        s = win.offset + win.width / 2
        p = wl.point(s, WALL_T + 0.35)
        z = win.sill + win.height / 2
        x_ax = (wl.u[0], wl.u[1], 0.0)
        z_ax = (wl.n[0], wl.n[1], 0.0)
        y_ax = (0.0, 0.0, 1.0)
        rot = [[x_ax[i], y_ax[i], z_ax[i]] for i in range(3)]
        out.append({"name": f"window_light_{k}", "location": [p[0], p[1], z], "rotation": rot,
                    "size": [win.width, win.height], "watts": L.window_W, "cct_K": L.window_cct_K})
    return out


def build_plan(spec: SceneSpec, layout: Layout, views: Sequence[CamSpec], quality: str, catalog,
               out_dir: str | None = None, *, save_blend: str | None = None, strict: bool = True) -> Plan:
    if quality not in RENDER_QUALITY:
        raise PlanError(f"unknown quality {quality!r}")
    spec.validate()
    layout.validate(spec)
    views = tuple(views)
    if len({v.key for v in views}) != len(views):
        raise PlanError("duplicate view keys")
    elements = set(spec.element_eids(layout))
    for v in views:
        if v.kind == "focus" and v.focus_eid not in elements:
            raise PlanError(f"focus element {v.focus_eid!r} is not placed in the layout (elements: "
                            f"{sorted(elements)})")
    warnings: list[str] = []
    shell = spec.room.shell
    q = RENDER_QUALITY[quality]

    prisms = [p.to_dict() for p in shell_prisms(shell)]
    rug = rug_border = None
    if spec.room.rug is not None and "rug" in layout.poses:
        rug = _surface(spec, "rug", catalog, warnings, strict)
        design = _rug_design(spec.room.rug.mat)
        if design is None or design.is_plain:
            prisms.append(rug_prism(layout.poses["rug"]).to_dict())
        else:
            prisms += rug_prisms(design, layout.poses["rug"])
            if design.border is not None:
                rug_border = _border_surface(design.border, spec.room.rug.hsv_tint, catalog, warnings, strict)

    ctx = cameras.SceneCtx.build(spec, layout)
    planes = hide_planes(shell)
    objects = []
    for o in spec.objects:
        if o.eid not in layout.poses:
            continue
        try:
            rec = catalog.asset(o.asset)
        except CatalogError as e:
            if strict:
                raise PlanError(str(e)) from None
            warnings.append(f"object {o.eid}: {e}; skipped")
            continue
        pose = layout.poses[o.eid]
        lamp = None
        if o.type in LAMP_TYPES:
            frac, watts = LAMP_TYPES[o.type]
            lamp = {"height_frac": frac, "watts": watts, "cct_K": LAMP_CCT_K}
        wall = ctx.wall_mounted.get(o.eid)
        objects.append({"eid": o.eid, "pass_index": pass_index(o.eid), "type": o.type, "placement": o.placement,
                        "asset": rec.to_dict(), "pose": pose.to_dict(), "tint": list(o.tint), "lamp": lamp,
                        "hide_plane": None if wall is None else list(planes[f"wall:{wall}"])})

    poly = ccw(shell.polygon)
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    W, D = max(xs) - min(xs), max(ys) - min(ys)
    cx, cy = interior_point(poly)
    L = spec.lighting
    try:
        hdri = catalog.hdri(L.hdri)
    except CatalogError as e:
        if strict:
            raise PlanError(str(e)) from None
        warnings.append(f"lighting: {e}; no HDRI fill")
        hdri = None
    lights = {
        "ceiling": {"location": [cx, cy, shell.height - 0.02], "size": [min(max(0.3 * W, 0.8), 2.0),
                                                                       min(max(0.3 * D, 0.6), 1.5)],
                    "watts": L.ceiling_W, "cct_K": L.ceiling_cct_K},
        "windows": _window_lights(spec),
        "lamps_on": L.lamps_on,
    }

    try:
        cams = [cameras.compute(ctx, v, quality).to_dict() for v in views]
    except cameras.CameraError as e:
        raise PlanError(str(e)) from None

    pidx = {e: pass_index(e) for e in spec.element_eids(layout)}
    data = {
        "version": PLAN_VERSION,
        "render_key": None,
        "spec_hash": spec.spec_hash(),
        "layout_hash": layout_hash(layout),
        "quality": quality,
        "denoise": q.denoise,
        "png_16bit": quality == "figure",
        "out_dir": out_dir,
        "look": {k: (list(v) if isinstance(v, tuple) else v) for k, v in LOOK.items()},
        "shell": {"height": shell.height, "prisms": prisms, "room_size": [W, D],
                  "hide_planes": {g: list(v) for g, v in planes.items()}},
        "surfaces": {"wall": _surface(spec, "wall", catalog, warnings, strict),
                     "floor": _surface(spec, "floor", catalog, warnings, strict), "rug": rug,
                     **({"rug_border": rug_border} if rug_border is not None else {})},
        "objects": objects,
        "lights": lights,
        "world": {"hdri": hdri, "strength": L.hdri_strength, "backdrop_rgb": list(LOOK["backdrop_rgb"])},
        "views": cams,
        "pass_index": pidx,
        "save_blend": save_blend,
        "warnings": list(warnings),
    }

    json.dumps(data, allow_nan=False)
    data["render_key"] = plan_key(data)
    return Plan(data, tuple(warnings))
