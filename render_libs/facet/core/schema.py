from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import Any

JSONValue = Any

SCHEMA_VERSION = 2


ROOM_TYPES_CORE: tuple[str, ...] = ("living", "bedroom", "dining", "office")
ROOM_TYPES: tuple[str, ...] = ROOM_TYPES_CORE + ("kitchen", "bathroom")


TEMPLATE_VARS: Mapping[str, Mapping[str, tuple[Any, ...]]] = MappingProxyType({
    "living": MappingProxyType({
        "seating": ("tv_facing", "conversation", "L_shape", "U_shape"),
        "anchor": ("against_wall", "floating"),
        "symmetry": ("mirror", "asymmetric"),
        "reading_corner": (False, True),
    }),
    "bedroom": MappingProxyType({
        "bed": ("centered_on_wall", "corner"),
        "nightstands": ("paired", "single", "none"),
        "extra": ("none", "desk", "reading_chair", "bench_at_foot"),
    }),
    "dining": MappingProxyType({
        "table": ("parallel_to_long_wall", "perpendicular"),
        "chairs": (4, 6),
        "sideboard": (True, False),
        "bench_side": ("none", "one"),
    }),
    "office": MappingProxyType({
        "desk_facing": ("wall", "window", "room"),
        "reading_chair": (True, False),
        "shelving": (1, 2, 3),
        "meeting_table": ("none", "small"),
    }),
    "kitchen": MappingProxyType({}),
    "bathroom": MappingProxyType({}),
})

KNOB_BOUNDS: Mapping[str, tuple[float, float]] = MappingProxyType({
    "density": (0.0, 1.0), "clearance_m": (0.6, 1.0), "wall_hugging": (0.0, 1.0)})


LIGHT_BOUNDS: Mapping[str, tuple[float, float]] = MappingProxyType({
    "ceiling_cct_K": (2400.0, 6500.0), "ceiling_W": (80.0, 400.0), "window_W": (0.0, 400.0),
    "window_cct_K": (5000.0, 6500.0), "hdri_strength": (0.3, 0.6)})


TINT_BOUNDS: tuple[tuple[float, float], ...] = ((-0.5, 0.5), (0.0, 2.0), (0.0, 2.0))
NEUTRAL_TINT: tuple[float, float, float] = (0.0, 1.0, 1.0)


PLACEMENTS: tuple[str, ...] = ("free", "wall", "corner", "wall_mounted", "on_top", "ceiling")
RELATION_KINDS: tuple[str, ...] = (
    "facing", "near", "in_front_of", "beside", "behind", "aligned", "on_top_of", "around", "centered_on")


ORIGINS: tuple[str, ...] = ("template", "edit", "critique", "generator")
DOOR_SWINGS: tuple[str, ...] = ("in_left", "in_right", "out_left", "out_right", "none")
SURFACE_EIDS: tuple[str, ...] = ("wall", "floor", "rug")
ADDED_SLOT = "added"

VIEW_KINDS: tuple[str, ...] = ("cutaway", "eye_A", "eye_B", "focus", "top")
TILE_VIEWS: tuple[str, ...] = ("cutaway", "eye_A", "focus")
STANDARD_VIEWS: tuple[str, ...] = ("cutaway", "eye_A", "eye_B")

CAM_DEFAULTS: Mapping[str, Mapping[str, float]] = MappingProxyType({
    "cutaway": MappingProxyType({"lens_mm": 32.0, "azimuth_deg": -40.0, "elevation_deg": 35.0}),
    "eye_A": MappingProxyType({"lens_mm": 23.0, "height_m": 1.45, "target_height_m": 0.75}),
    "eye_B": MappingProxyType({"lens_mm": 23.0, "height_m": 1.45, "target_height_m": 0.75}),
    "focus": MappingProxyType({"lens_mm": 35.0, "fill": 0.6, "n_azimuth": 8.0}),
    "top": MappingProxyType({"ortho_margin_m": 0.3}),
})


@dataclass(frozen=True)
class RenderQuality:

    width: int
    height: int
    samples: int
    denoise: bool = True
    inset: tuple[int, int] | None = None


RENDER_QUALITY: Mapping[str, RenderQuality] = MappingProxyType({
    "corpus": RenderQuality(640, 480, 64),
    "sim": RenderQuality(384, 288, 32),
    "evalpool": RenderQuality(512, 384, 32),
    "human": RenderQuality(1024, 768, 128, inset=(512, 384)),
    "final": RenderQuality(1024, 768, 128),
    "figure": RenderQuality(3200, 2400, 512),
})

EDIT_OPS: tuple[str, ...] = (
    "recolor", "material_swap", "asset_swap", "relight", "add", "remove", "relayout")


SLATE_SIZE = 4
MAX_CLICKS = 3
MAX_CRITIQUE_WORDS = 40
MAX_BRIEF_WORDS = 20
RATING_RANGE: tuple[int, int] = (1, 7)
CLICK_MIN_SHARE = 0.002

_EID_RX = re.compile(r"^(wall|floor|rug|[ox](0|[1-9][0-9]{0,3}))$")
_IDENT_RX = re.compile(r"^[a-z][a-z0-9_]*$")
_MAT_RX = re.compile(r"^(acg|ph):[A-Za-z0-9_.\-]+$")
_HDRI_RX = re.compile(r"^ph:[A-Za-z0-9_.\-]+$")
_ASSET_RX = re.compile(r"^([0-9a-f]{32}|[a-z][a-z0-9_]*:[A-Za-z0-9_.:\-]+)$")
_EPS = 1e-9


class SchemaError(ValueError):
    pass


def pass_index(eid: str) -> int:
    if not _EID_RX.match(eid):
        raise SchemaError(f"eid: invalid element id {eid!r}")
    if eid in SURFACE_EIDS:
        return SURFACE_EIDS.index(eid) + 1
    n = int(eid[1:])
    return (16 if eid[0] == "o" else 16384) + n


def eid_from_pass_index(idx: int) -> str | None:
    if 1 <= idx <= 3:
        return SURFACE_EIDS[idx - 1]
    if 16 <= idx < 16 + 10000:
        return f"o{idx - 16}"
    if 16384 <= idx < 16384 + 10000:
        return f"x{idx - 16384}"
    return None


def is_eid(s: Any) -> bool:
    return isinstance(s, str) and bool(_EID_RX.match(s))


def word_count(text: str) -> int:
    return len(text.split())


def _freeze(m: Mapping[str, Any] | None) -> Mapping[str, Any]:
    return MappingProxyType(dict(m or {}))


def _set(obj: Any, name: str, value: Any) -> None:
    object.__setattr__(obj, name, value)


def _keys(d: Any, allowed: Iterable[str], path: str, required: Iterable[str] = ()) -> None:
    if not isinstance(d, Mapping):
        raise SchemaError(f"{path}: expected an object, got {type(d).__name__}")
    extra = set(d) - set(allowed)
    if extra:
        raise SchemaError(f"{path}: unknown keys {sorted(extra)}")
    missing = set(required) - set(d)
    if missing:
        raise SchemaError(f"{path}: missing keys {sorted(missing)}")


def _num(x: Any, path: str) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise SchemaError(f"{path}: expected a number, got {x!r}")
    if not math.isfinite(x):
        raise SchemaError(f"{path}: not finite ({x!r})")
    return float(x)


def _int(x: Any, path: str) -> int:
    if isinstance(x, bool) or not isinstance(x, int):
        raise SchemaError(f"{path}: expected an integer, got {x!r}")
    return x


def _str(x: Any, path: str, rx: re.Pattern[str] | None = None) -> str:
    if not isinstance(x, str) or not x:
        raise SchemaError(f"{path}: expected a non-empty string, got {x!r}")
    if rx is not None and not rx.match(x):
        raise SchemaError(f"{path}: {x!r} does not match {rx.pattern}")
    return x


def _in_range(x: float, lo: float, hi: float, path: str) -> None:
    _num(x, path)
    if not (lo - _EPS <= x <= hi + _EPS):
        raise SchemaError(f"{path}: {x} outside [{lo}, {hi}]")


def _json_ok(v: Any, path: str) -> None:
    try:
        json.dumps(_plain(v), allow_nan=False)
    except (TypeError, ValueError) as err:
        raise SchemaError(f"{path}: not JSON-serializable ({err})") from None


def _plain(v: Any) -> Any:
    if isinstance(v, Mapping):
        return {str(k): _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    return v


def _rounded(v: Any, nd: int = 6) -> Any:
    if isinstance(v, float):
        r = round(v, nd)
        return 0.0 if r == 0 else r
    if isinstance(v, dict):
        return {k: _rounded(x, nd) for k, x in v.items()}
    if isinstance(v, list):
        return [_rounded(x, nd) for x in v]
    return v


def _tint(t: Any, path: str) -> tuple[float, float, float]:
    if not isinstance(t, (list, tuple)) or len(t) != 3:
        raise SchemaError(f"{path}: expected [dh, s_scale, v_scale], got {t!r}")
    return (_num(t[0], f"{path}[0]"), _num(t[1], f"{path}[1]"), _num(t[2], f"{path}[2]"))


def _check_tint(t: tuple[float, float, float], path: str) -> None:
    for j, (lo, hi) in enumerate(TINT_BOUNDS):
        _in_range(t[j], lo, hi, f"{path}[{j}]")


def _polygon_area(poly: Sequence[tuple[float, float]]) -> float:
    n = len(poly)
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % n][1] - poly[(i + 1) % n][0] * poly[i][1] for i in range(n))


def _segments_cross(p1, p2, p3, p4) -> bool:
    def orient(a, b, c):
        v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        return 0 if abs(v) < 1e-12 else (1 if v > 0 else -1)

    def on_seg(a, b, c):
        return min(a[0], b[0]) - 1e-12 <= c[0] <= max(a[0], b[0]) + 1e-12 and \
            min(a[1], b[1]) - 1e-12 <= c[1] <= max(a[1], b[1]) + 1e-12

    o1, o2, o3, o4 = orient(p1, p2, p3), orient(p1, p2, p4), orient(p3, p4, p1), orient(p3, p4, p2)
    if o1 != o2 and o3 != o4:
        return True
    return any(o == 0 and on_seg(a, b, c) for o, a, b, c in
               ((o1, p1, p2, p3), (o2, p1, p2, p4), (o3, p3, p4, p1), (o4, p3, p4, p2)))


def edge_length(poly: Sequence[tuple[float, float]], i: int) -> float:
    a, b = poly[i], poly[(i + 1) % len(poly)]
    return math.hypot(b[0] - a[0], b[1] - a[1])


@dataclass(frozen=True)
class Door:

    wall: int
    offset: float
    width: float = 0.9
    height: float = 2.1
    swing: str = "in_left"

    def to_dict(self) -> dict[str, Any]:
        return {"wall": self.wall, "offset": self.offset, "width": self.width, "height": self.height,
                "swing": self.swing}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], path: str = "door") -> Door:
        _keys(d, ("wall", "offset", "width", "height", "swing"), path, ("wall", "offset"))
        return cls(wall=_int(d["wall"], f"{path}.wall"), offset=_num(d["offset"], f"{path}.offset"),
                   width=_num(d.get("width", 0.9), f"{path}.width"),
                   height=_num(d.get("height", 2.1), f"{path}.height"),
                   swing=_str(d.get("swing", "in_left"), f"{path}.swing"))


@dataclass(frozen=True)
class Window:

    wall: int
    offset: float
    width: float
    sill: float = 0.8
    height: float = 1.4

    def to_dict(self) -> dict[str, Any]:
        return {"wall": self.wall, "offset": self.offset, "width": self.width, "sill": self.sill,
                "height": self.height}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], path: str = "window") -> Window:
        _keys(d, ("wall", "offset", "width", "sill", "height"), path, ("wall", "offset", "width"))
        return cls(wall=_int(d["wall"], f"{path}.wall"), offset=_num(d["offset"], f"{path}.offset"),
                   width=_num(d["width"], f"{path}.width"), sill=_num(d.get("sill", 0.8), f"{path}.sill"),
                   height=_num(d.get("height", 1.4), f"{path}.height"))


@dataclass(frozen=True)
class Shell:

    shell_id: str
    room_type: str
    polygon: tuple[tuple[float, float], ...]
    height: float = 2.7
    doors: tuple[Door, ...] = ()
    windows: tuple[Window, ...] = ()

    def __post_init__(self) -> None:
        _set(self, "polygon", tuple((float(p[0]), float(p[1])) for p in self.polygon))
        _set(self, "doors", tuple(self.doors))
        _set(self, "windows", tuple(self.windows))

    @property
    def area(self) -> float:
        return abs(_polygon_area(self.polygon))

    def wall_length(self, i: int) -> float:
        return edge_length(self.polygon, i)

    def validate(self, path: str = "shell") -> None:
        _str(self.shell_id, f"{path}.shell_id")
        if self.room_type not in ROOM_TYPES:
            raise SchemaError(f"{path}.type: {self.room_type!r} not in {ROOM_TYPES}")
        poly = self.polygon
        if len(poly) < 3:
            raise SchemaError(f"{path}.polygon: needs >= 3 vertices")
        for i, p in enumerate(poly):
            _num(p[0], f"{path}.polygon[{i}][0]")
            _num(p[1], f"{path}.polygon[{i}][1]")
        n = len(poly)
        for i in range(n):
            if edge_length(poly, i) < 1e-6:
                raise SchemaError(f"{path}.polygon: zero-length wall {i}")
        signed = _polygon_area(poly)
        if signed <= 0:
            raise SchemaError(f"{path}.polygon: must be counter-clockwise with positive area (got {signed:.3f})")
        if signed < 1.0:
            raise SchemaError(f"{path}.polygon: area {signed:.3f} m^2 is implausibly small")
        for i in range(n):
            for j in range(i + 1, n):
                if j == i + 1 or (i == 0 and j == n - 1):
                    continue
                if _segments_cross(poly[i], poly[(i + 1) % n], poly[j], poly[(j + 1) % n]):
                    raise SchemaError(f"{path}.polygon: walls {i} and {j} intersect (not a simple polygon)")
        _in_range(self.height, 2.0, 6.0, f"{path}.height")
        spans: dict[int, list[tuple[float, float, str]]] = {}
        for k, dr in enumerate(self.doors):
            p = f"{path}.doors[{k}]"
            self._check_opening(dr.wall, dr.offset, dr.width, p)
            _in_range(dr.width, 0.5, 3.0, f"{p}.width")
            _in_range(dr.height, 1.8, self.height, f"{p}.height")
            if dr.swing not in DOOR_SWINGS:
                raise SchemaError(f"{p}.swing: {dr.swing!r} not in {DOOR_SWINGS}")
            spans.setdefault(dr.wall, []).append((dr.offset, dr.offset + dr.width, p))
        for k, w in enumerate(self.windows):
            p = f"{path}.windows[{k}]"
            self._check_opening(w.wall, w.offset, w.width, p)
            _in_range(w.width, 0.2, self.wall_length(w.wall), f"{p}.width")
            _in_range(w.sill, 0.0, self.height, f"{p}.sill")
            if w.height <= 0 or w.sill + w.height > self.height + _EPS:
                raise SchemaError(f"{p}: sill + height exceeds the room height")
            spans.setdefault(w.wall, []).append((w.offset, w.offset + w.width, p))
        for wall, ss in spans.items():
            ss.sort()
            for a, b in zip(ss, ss[1:]):
                if b[0] < a[1] - _EPS:
                    raise SchemaError(f"{b[2]}: overlaps {a[2]} on wall {wall}")

    def _check_opening(self, wall: int, offset: float, width: float, p: str) -> None:
        if not 0 <= wall < len(self.polygon):
            raise SchemaError(f"{p}.wall: {wall} is not a wall index (0..{len(self.polygon) - 1})")
        if offset < -_EPS or offset + width > self.wall_length(wall) + _EPS:
            raise SchemaError(f"{p}: opening [{offset}, {offset + width}] exceeds wall {wall} "
                              f"(length {self.wall_length(wall):.3f})")

    def to_dict(self) -> dict[str, Any]:
        return {"shell_id": self.shell_id, "type": self.room_type, "polygon": [list(p) for p in self.polygon],
                "height": self.height, "doors": [d.to_dict() for d in self.doors],
                "windows": [w.to_dict() for w in self.windows]}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], path: str = "shell", *, validate: bool = True,
                  _extra: Iterable[str] = ()) -> Shell:
        _keys(d, ("shell_id", "type", "polygon", "height", "doors", "windows", *_extra), path,
              ("shell_id", "type", "polygon"))
        poly = d["polygon"]
        if not isinstance(poly, (list, tuple)) or not all(isinstance(p, (list, tuple)) and len(p) == 2 for p in poly):
            raise SchemaError(f"{path}.polygon: expected a list of [x, y]")
        s = cls(shell_id=_str(d["shell_id"], f"{path}.shell_id"), room_type=_str(d["type"], f"{path}.type"),
                polygon=tuple((_num(p[0], f"{path}.polygon"), _num(p[1], f"{path}.polygon")) for p in poly),
                height=_num(d.get("height", 2.7), f"{path}.height"),
                doors=tuple(Door.from_dict(x, f"{path}.doors[{i}]") for i, x in enumerate(d.get("doors", []))),
                windows=tuple(Window.from_dict(x, f"{path}.windows[{i}]")
                              for i, x in enumerate(d.get("windows", []))))
        if validate:
            s.validate(path)
        return s

    def to_json(self, indent: int | None = None) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    @classmethod
    def from_json(cls, text: str, *, validate: bool = True) -> Shell:
        return cls.from_dict(json.loads(text), validate=validate)


@dataclass(frozen=True)
class Surface:

    mat: str
    hsv_tint: tuple[float, float, float] = NEUTRAL_TINT

    def __post_init__(self) -> None:
        _set(self, "hsv_tint", tuple(float(x) for x in self.hsv_tint))

    def validate(self, path: str) -> None:
        _str(self.mat, f"{path}.mat", _MAT_RX)
        _check_tint(self.hsv_tint, f"{path}.hsv_tint")

    def to_dict(self) -> dict[str, Any]:
        return {"mat": self.mat, "hsv_tint": list(self.hsv_tint)}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], path: str) -> Surface:
        _keys(d, ("mat", "hsv_tint"), path, ("mat",))
        return cls(mat=_str(d["mat"], f"{path}.mat"),
                   hsv_tint=_tint(d.get("hsv_tint", NEUTRAL_TINT), f"{path}.hsv_tint"))


@dataclass(frozen=True)
class RoomSpec:

    shell: Shell
    wall: Surface
    floor: Surface
    rug: Surface | None = None

    @property
    def room_type(self) -> str:
        return self.shell.room_type

    def validate(self, path: str = "room") -> None:
        self.shell.validate(path)
        self.wall.validate(f"{path}.wall")
        self.floor.validate(f"{path}.floor")
        if self.rug is not None:
            self.rug.validate(f"{path}.rug")

    def to_dict(self) -> dict[str, Any]:
        d = self.shell.to_dict()
        d.update(wall=self.wall.to_dict(), floor=self.floor.to_dict(),
                 rug=None if self.rug is None else self.rug.to_dict())
        return d

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], path: str = "room") -> RoomSpec:
        shell = Shell.from_dict(d, path, validate=False, _extra=("wall", "floor", "rug"))
        if "wall" not in d or "floor" not in d:
            raise SchemaError(f"{path}: missing keys wall/floor")
        rug = d.get("rug")
        return cls(shell=shell, wall=Surface.from_dict(d["wall"], f"{path}.wall"),
                   floor=Surface.from_dict(d["floor"], f"{path}.floor"),
                   rug=None if rug is None else Surface.from_dict(rug, f"{path}.rug"))


@dataclass(frozen=True)
class Lighting:

    ceiling_cct_K: float = 3500.0
    ceiling_W: float = 200.0
    lamps_on: bool = False
    window_W: float = 250.0
    window_cct_K: float = 6000.0
    hdri: str = "ph:aft_lounge"
    hdri_strength: float = 0.4

    _KEYS = ("ceiling_cct_K", "ceiling_W", "lamps_on", "window_W", "window_cct_K", "hdri", "hdri_strength")

    def validate(self, path: str = "lighting") -> None:
        for k, (lo, hi) in LIGHT_BOUNDS.items():
            _in_range(getattr(self, k), lo, hi, f"{path}.{k}")
        if not isinstance(self.lamps_on, bool):
            raise SchemaError(f"{path}.lamps_on: expected a bool")
        _str(self.hdri, f"{path}.hdri", _HDRI_RX)

    def to_dict(self) -> dict[str, Any]:
        return {k: getattr(self, k) for k in self._KEYS}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], path: str = "lighting") -> Lighting:
        _keys(d, cls._KEYS, path, cls._KEYS)
        if not isinstance(d["lamps_on"], bool):
            raise SchemaError(f"{path}.lamps_on: expected a bool")
        return cls(**{k: (d[k] if k in ("lamps_on", "hdri") else _num(d[k], f"{path}.{k}")) for k in cls._KEYS})


@dataclass(frozen=True)
class Knobs:

    density: float = 0.4
    clearance_m: float = 0.8
    wall_hugging: float = 0.5

    def validate(self, path: str = "knobs") -> None:
        for k, (lo, hi) in KNOB_BOUNDS.items():
            _in_range(getattr(self, k), lo, hi, f"{path}.{k}")

    def to_dict(self) -> dict[str, Any]:
        return {"density": self.density, "clearance_m": self.clearance_m, "wall_hugging": self.wall_hugging}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], path: str = "knobs") -> Knobs:
        _keys(d, tuple(KNOB_BOUNDS), path, tuple(KNOB_BOUNDS))
        return cls(**{k: _num(d[k], f"{path}.{k}") for k in KNOB_BOUNDS})


@dataclass(frozen=True)
class LayoutSpec:

    template: Mapping[str, Any]
    knobs: Knobs = field(default_factory=Knobs)

    def __post_init__(self) -> None:
        _set(self, "template", _freeze(self.template))

    def validate(self, room_type: str, path: str = "layout") -> None:
        spec_vars = TEMPLATE_VARS.get(room_type)
        if spec_vars is None:
            raise SchemaError(f"{path}.template: unknown room type {room_type!r}")
        if set(self.template) != set(spec_vars):
            raise SchemaError(f"{path}.template: keys {sorted(self.template)} != {sorted(spec_vars)} "
                              f"for room type {room_type!r}")
        for k, v in self.template.items():
            allowed = spec_vars[k]
            if not any(type(v) is type(a) and v == a for a in allowed):
                raise SchemaError(f"{path}.template.{k}: {v!r} not in {allowed}")
        self.knobs.validate(f"{path}.knobs")

    def to_dict(self) -> dict[str, Any]:
        return {"template": dict(self.template), "knobs": self.knobs.to_dict()}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], path: str = "layout") -> LayoutSpec:
        _keys(d, ("template", "knobs"), path, ("template", "knobs"))
        if not isinstance(d["template"], Mapping):
            raise SchemaError(f"{path}.template: expected an object")
        return cls(template=dict(d["template"]), knobs=Knobs.from_dict(d["knobs"], f"{path}.knobs"))

    @staticmethod
    def default(room_type: str) -> LayoutSpec:
        return LayoutSpec(template={k: v[0] for k, v in TEMPLATE_VARS[room_type].items()}, knobs=Knobs())


@dataclass(frozen=True)
class Relation:

    kind: str
    target: str
    params: tuple[float, ...] = ()

    def __post_init__(self) -> None:
        _set(self, "params", tuple(float(x) for x in self.params))

    def to_list(self) -> list[Any]:
        return [self.kind, self.target, *self.params]

    @classmethod
    def from_list(cls, x: Any, path: str) -> Relation:
        if not isinstance(x, (list, tuple)) or len(x) < 2:
            raise SchemaError(f"{path}: expected [kind, target, *params], got {x!r}")
        return cls(kind=_str(x[0], f"{path}[0]"), target=_str(x[1], f"{path}[1]"),
                   params=tuple(_num(p, f"{path}[{i + 2}]") for i, p in enumerate(x[2:])))


@dataclass(frozen=True)
class ObjectSpec:

    eid: str
    slot: str
    type: str
    asset: str
    placement: str = "free"
    hsv_tint: tuple[float, float, float] | None = None
    scale: float = 1.0
    relations: tuple[Relation, ...] = ()
    origin: str = "template"

    def __post_init__(self) -> None:
        if self.hsv_tint is not None:
            _set(self, "hsv_tint", tuple(float(x) for x in self.hsv_tint))
        _set(self, "relations", tuple(self.relations))

    @property
    def tint(self) -> tuple[float, float, float]:
        return NEUTRAL_TINT if self.hsv_tint is None else self.hsv_tint

    def validate(self, path: str) -> None:
        if not is_eid(self.eid) or self.eid in SURFACE_EIDS:
            raise SchemaError(f"{path}.eid: {self.eid!r} is not an object eid (o<N> or x<N>)")
        _str(self.slot, f"{path}.slot", _IDENT_RX)
        _str(self.type, f"{path}.type", _IDENT_RX)
        _str(self.asset, f"{path}.asset", _ASSET_RX)
        if self.placement not in PLACEMENTS:
            raise SchemaError(f"{path}.placement: {self.placement!r} not in {PLACEMENTS}")
        if self.hsv_tint is not None:
            _check_tint(self.hsv_tint, f"{path}.hsv_tint")
        _in_range(self.scale, 0.25, 4.0, f"{path}.scale")
        if self.origin not in ORIGINS:
            raise SchemaError(f"{path}.origin: {self.origin!r} not in {ORIGINS}")
        if self.origin == "critique" and self.slot != ADDED_SLOT:
            raise SchemaError(f"{path}.slot: critique-added objects use slot {ADDED_SLOT!r}")
        for j, r in enumerate(self.relations):
            if r.kind not in RELATION_KINDS:
                raise SchemaError(f"{path}.relations[{j}]: kind {r.kind!r} not in {RELATION_KINDS}")
            if r.target == self.eid:
                raise SchemaError(f"{path}.relations[{j}]: relation to itself")

    def to_dict(self) -> dict[str, Any]:
        return {"eid": self.eid, "slot": self.slot, "type": self.type, "asset": self.asset,
                "hsv_tint": None if self.hsv_tint is None else list(self.hsv_tint), "scale": self.scale,
                "placement": self.placement, "relations": [r.to_list() for r in self.relations],
                "origin": self.origin}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], path: str) -> ObjectSpec:
        _keys(d, ("eid", "slot", "type", "asset", "hsv_tint", "scale", "placement", "relations", "origin"),
              path, ("eid", "slot", "type", "asset"))
        tint = d.get("hsv_tint")
        return cls(eid=_str(d["eid"], f"{path}.eid"), slot=_str(d["slot"], f"{path}.slot"),
                   type=_str(d["type"], f"{path}.type"), asset=_str(d["asset"], f"{path}.asset"),
                   placement=_str(d.get("placement", "free"), f"{path}.placement"),
                   hsv_tint=None if tint is None else _tint(tint, f"{path}.hsv_tint"),
                   scale=_num(d.get("scale", 1.0), f"{path}.scale"),
                   relations=tuple(Relation.from_list(r, f"{path}.relations[{i}]")
                                   for i, r in enumerate(d.get("relations", []))),
                   origin=_str(d.get("origin", "template"), f"{path}.origin"))


@dataclass(frozen=True)
class SceneSpec:

    room: RoomSpec
    lighting: Lighting
    layout: LayoutSpec
    objects: tuple[ObjectSpec, ...] = ()

    def __post_init__(self) -> None:
        _set(self, "objects", tuple(self.objects))


    @property
    def room_type(self) -> str:
        return self.room.shell.room_type

    def element_eids(self, layout: Layout | None = None) -> tuple[str, ...]:
        out = ["wall", "floor"]
        if self.room.rug is not None and (layout is None or "rug" in layout.poses):
            out.append("rug")
        out += [o.eid for o in self.objects if layout is None or o.eid in layout.poses]
        return tuple(out)

    def element_type(self, eid: str) -> str:
        return eid if eid in SURFACE_EIDS else self.object(eid).type

    def object(self, eid: str) -> ObjectSpec:
        for o in self.objects:
            if o.eid == eid:
                return o
        raise KeyError(eid)

    def surface(self, eid: str) -> Surface | None:
        return {"wall": self.room.wall, "floor": self.room.floor, "rug": self.room.rug}[eid]

    def new_eid(self, prefix: str = "x") -> str:
        if prefix not in ("o", "x"):
            raise ValueError("prefix must be 'o' or 'x'")
        used = {o.eid for o in self.objects}
        n = 0
        while f"{prefix}{n}" in used:
            n += 1
        return f"{prefix}{n}"


    def validate(self, path: str = "spec") -> None:
        self.room.validate(f"{path}.room")
        self.lighting.validate(f"{path}.lighting")
        self.layout.validate(self.room_type, f"{path}.layout")
        seen: set[str] = set()
        for i, o in enumerate(self.objects):
            o.validate(f"{path}.objects[{i}]")
            if o.eid in seen:
                raise SchemaError(f"{path}.objects[{i}].eid: duplicate {o.eid!r}")
            seen.add(o.eid)
        for i, o in enumerate(self.objects):
            for j, r in enumerate(o.relations):
                if r.target not in seen:
                    raise SchemaError(f"{path}.objects[{i}].relations[{j}]: unknown target {r.target!r}")

    def spec_hash(self) -> str:
        canon = json.dumps(_rounded(self.to_dict()), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canon.encode()).hexdigest()


    def to_dict(self) -> dict[str, Any]:
        return {"version": SCHEMA_VERSION, "room": self.room.to_dict(), "lighting": self.lighting.to_dict(),
                "layout": self.layout.to_dict(), "objects": [o.to_dict() for o in self.objects]}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], *, validate: bool = True, path: str = "spec") -> SceneSpec:
        _keys(d, ("version", "room", "lighting", "layout", "objects"), path, ("room", "lighting", "layout"))
        if d.get("version", SCHEMA_VERSION) != SCHEMA_VERSION:
            raise SchemaError(f"{path}.version: expected {SCHEMA_VERSION}, got {d.get('version')!r}")
        objs = d.get("objects", [])
        if not isinstance(objs, list):
            raise SchemaError(f"{path}.objects: expected a list")
        s = cls(room=RoomSpec.from_dict(d["room"], f"{path}.room"),
                lighting=Lighting.from_dict(d["lighting"], f"{path}.lighting"),
                layout=LayoutSpec.from_dict(d["layout"], f"{path}.layout"),
                objects=tuple(ObjectSpec.from_dict(o, f"{path}.objects[{i}]") for i, o in enumerate(objs)))
        if validate:
            s.validate(path)
        return s

    def to_json(self, indent: int | None = None) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    @classmethod
    def from_json(cls, text: str, *, validate: bool = True) -> SceneSpec:
        return cls.from_dict(json.loads(text), validate=validate)


def validate(spec: SceneSpec) -> None:
    spec.validate()


@dataclass(frozen=True)
class Pose:

    x: float
    y: float
    z: float
    yaw: float
    size: tuple[float, float, float]

    def __post_init__(self) -> None:
        _set(self, "size", tuple(float(v) for v in self.size))

    def corners_xy(self) -> tuple[tuple[float, float], ...]:
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        hx, hy = self.size[0] / 2, self.size[1] / 2
        return tuple((self.x + c * px - s * py, self.y + s * px + c * py)
                     for px, py in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)))

    def front_xy(self) -> tuple[float, float]:
        return (math.sin(self.yaw), -math.cos(self.yaw))

    def validate(self, path: str) -> None:
        for k in ("x", "y", "z", "yaw"):
            _num(getattr(self, k), f"{path}.{k}")
        if len(self.size) != 3 or any(_num(v, f"{path}.size") <= 0 for v in self.size):
            raise SchemaError(f"{path}.size: expected 3 positive numbers, got {self.size}")

    def to_dict(self) -> dict[str, Any]:
        return {"x": self.x, "y": self.y, "z": self.z, "yaw": self.yaw, "size": list(self.size)}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], path: str) -> Pose:
        _keys(d, ("x", "y", "z", "yaw", "size"), path, ("x", "y", "z", "yaw", "size"))
        sz = d["size"]
        if not isinstance(sz, (list, tuple)) or len(sz) != 3:
            raise SchemaError(f"{path}.size: expected [sx, sy, sz]")
        return cls(**{k: _num(d[k], f"{path}.{k}") for k in ("x", "y", "z", "yaw")},
                   size=tuple(_num(v, f"{path}.size") for v in sz))


@dataclass(frozen=True)
class SolverStats:

    free_floor_frac: float | None = None
    symmetry: float | None = None
    mean_clearance_m: float | None = None
    n_groups: int | None = None
    anchor_wall_contact: float | None = None
    solve_time_s: float | None = None
    score: float | None = None
    extra: Mapping[str, float] = field(default_factory=dict)

    _KEYS = ("free_floor_frac", "symmetry", "mean_clearance_m", "n_groups", "anchor_wall_contact",
             "solve_time_s", "score")

    def __post_init__(self) -> None:
        _set(self, "extra", _freeze(self.extra))

    def validate(self, path: str = "stats") -> None:
        for k in self._KEYS:
            v = getattr(self, k)
            if v is not None:
                (_int if k == "n_groups" else _num)(v, f"{path}.{k}")
        for k, v in self.extra.items():
            _num(v, f"{path}.extra.{k}")

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {k: getattr(self, k) for k in self._KEYS}
        d["extra"] = dict(self.extra)
        return d

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], path: str = "stats") -> SolverStats:
        _keys(d, (*cls._KEYS, "extra"), path)
        return cls(**{k: d.get(k) for k in cls._KEYS}, extra=dict(d.get("extra", {})))


@dataclass(frozen=True)
class Layout:

    spec_hash: str
    seed: int
    poses: Mapping[str, Pose]
    dropped: tuple[str, ...] = ()
    stats: SolverStats = field(default_factory=SolverStats)

    def __post_init__(self) -> None:
        _set(self, "poses", _freeze(self.poses))
        _set(self, "dropped", tuple(self.dropped))

    def rebind(self, spec: SceneSpec) -> Layout:
        out = replace(self, spec_hash=spec.spec_hash())
        out.validate(spec)
        return out

    def validate(self, spec: SceneSpec | None = None, path: str = "layout") -> None:
        _str(self.spec_hash, f"{path}.spec_hash")
        _int(self.seed, f"{path}.seed")
        for eid, p in self.poses.items():
            if not is_eid(eid) or eid in ("wall", "floor"):
                raise SchemaError(f"{path}.poses: {eid!r} cannot have a pose")
            p.validate(f"{path}.poses.{eid}")
        both = set(self.poses) & set(self.dropped)
        if both:
            raise SchemaError(f"{path}: eids both posed and dropped: {sorted(both)}")
        self.stats.validate(f"{path}.stats")
        if spec is None:
            return
        if self.spec_hash != spec.spec_hash():
            raise SchemaError(f"{path}.spec_hash: layout was solved for a different spec")
        placeable = {o.eid for o in spec.objects} | ({"rug"} if spec.room.rug is not None else set())
        unknown = (set(self.poses) | set(self.dropped)) - placeable
        if unknown:
            raise SchemaError(f"{path}: eids not in the spec: {sorted(unknown)}")
        missing = placeable - set(self.poses) - set(self.dropped)
        if missing:
            raise SchemaError(f"{path}: spec elements neither posed nor dropped: {sorted(missing)}")

    def to_dict(self) -> dict[str, Any]:
        return {"spec_hash": self.spec_hash, "seed": self.seed,
                "poses": {k: p.to_dict() for k, p in self.poses.items()}, "dropped": list(self.dropped),
                "stats": self.stats.to_dict()}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], *, validate: bool = True, path: str = "layout") -> Layout:
        _keys(d, ("spec_hash", "seed", "poses", "dropped", "stats"), path, ("spec_hash", "seed", "poses"))
        if not isinstance(d["poses"], Mapping):
            raise SchemaError(f"{path}.poses: expected an object")
        lay = cls(spec_hash=_str(d["spec_hash"], f"{path}.spec_hash"), seed=_int(d["seed"], f"{path}.seed"),
                  poses={k: Pose.from_dict(v, f"{path}.poses.{k}") for k, v in d["poses"].items()},
                  dropped=tuple(_str(x, f"{path}.dropped") for x in d.get("dropped", [])),
                  stats=SolverStats.from_dict(d.get("stats", {}), f"{path}.stats"))
        if validate:
            lay.validate(path=path)
        return lay

    def to_json(self, indent: int | None = None) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    @classmethod
    def from_json(cls, text: str, *, validate: bool = True) -> Layout:
        return cls.from_dict(json.loads(text), validate=validate)


@dataclass(frozen=True)
class CamSpec:

    kind: str
    focus_eid: str | None = None
    width: int | None = None
    height: int | None = None
    samples: int | None = None
    params: Mapping[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _set(self, "params", _freeze(self.params))

    @property
    def key(self) -> str:
        return f"focus:{self.focus_eid}" if self.kind == "focus" else self.kind

    def param(self, name: str) -> float:
        return float(self.params.get(name, CAM_DEFAULTS[self.kind][name]))

    def validate(self, path: str = "cam") -> None:
        if self.kind not in VIEW_KINDS:
            raise SchemaError(f"{path}.kind: {self.kind!r} not in {VIEW_KINDS}")
        if (self.kind == "focus") != (self.focus_eid is not None):
            raise SchemaError(f"{path}.focus_eid: required for focus views and only for them")
        if self.focus_eid is not None and not is_eid(self.focus_eid):
            raise SchemaError(f"{path}.focus_eid: invalid eid {self.focus_eid!r}")
        for k in ("width", "height", "samples"):
            v = getattr(self, k)
            if v is not None and _int(v, f"{path}.{k}") <= 0:
                raise SchemaError(f"{path}.{k}: must be positive")
        extra = set(self.params) - set(CAM_DEFAULTS[self.kind])
        if extra:
            raise SchemaError(f"{path}.params: unknown keys {sorted(extra)} for {self.kind}")
        for k, v in self.params.items():
            _num(v, f"{path}.params.{k}")

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "focus_eid": self.focus_eid, "width": self.width, "height": self.height,
                "samples": self.samples, "params": dict(self.params)}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], path: str = "cam") -> CamSpec:
        _keys(d, ("kind", "focus_eid", "width", "height", "samples", "params"), path, ("kind",))
        return cls(kind=_str(d["kind"], f"{path}.kind"), focus_eid=d.get("focus_eid"), width=d.get("width"),
                   height=d.get("height"), samples=d.get("samples"), params=dict(d.get("params", {})))

    @staticmethod
    def tile_views(focus_eid: str) -> tuple[CamSpec, CamSpec, CamSpec]:
        return (CamSpec("cutaway"), CamSpec("eye_A"), CamSpec("focus", focus_eid=focus_eid))

    @staticmethod
    def standard_views() -> tuple[CamSpec, CamSpec, CamSpec]:
        return (CamSpec("cutaway"), CamSpec("eye_A"), CamSpec("eye_B"))


@dataclass(frozen=True)
class ViewRender:

    cam: CamSpec
    rgb: str
    index: str | None
    shares: Mapping[str, float]
    width: int
    height: int

    def __post_init__(self) -> None:
        _set(self, "shares", _freeze(self.shares))

    def validate(self, path: str = "view") -> None:
        self.cam.validate(f"{path}.cam")
        _str(self.rgb, f"{path}.rgb")
        if self.index is not None:
            _str(self.index, f"{path}.index")
        _int(self.width, f"{path}.width")
        _int(self.height, f"{path}.height")
        tot = 0.0
        for k, v in self.shares.items():
            if not is_eid(k):
                raise SchemaError(f"{path}.shares: invalid eid {k!r}")
            _in_range(v, 0.0, 1.0, f"{path}.shares.{k}")
            tot += v
        if tot > 1.0 + 1e-6:
            raise SchemaError(f"{path}.shares: sum {tot:.6f} > 1")

    def to_dict(self) -> dict[str, Any]:
        return {"cam": self.cam.to_dict(), "rgb": self.rgb, "index": self.index, "shares": dict(self.shares),
                "width": self.width, "height": self.height}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], path: str = "view") -> ViewRender:
        _keys(d, ("cam", "rgb", "index", "shares", "width", "height"), path, ("cam", "rgb", "width", "height"))
        return cls(cam=CamSpec.from_dict(d["cam"], f"{path}.cam"), rgb=d["rgb"], index=d.get("index"),
                   shares={k: _num(v, f"{path}.shares.{k}") for k, v in d.get("shares", {}).items()},
                   width=d["width"], height=d["height"])


@dataclass(frozen=True)
class RenderResult:

    spec_hash: str
    quality: str
    views: tuple[ViewRender, ...]
    blend: str | None = None
    tile: str | None = None
    meta: Mapping[str, JSONValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _set(self, "views", tuple(self.views))
        _set(self, "meta", _freeze(self.meta))

    def view(self, key: str) -> ViewRender:
        for v in self.views:
            if v.cam.key == key:
                return v
        raise KeyError(key)

    @property
    def keys(self) -> tuple[str, ...]:
        return tuple(v.cam.key for v in self.views)

    def validate(self, path: str = "render") -> None:
        _str(self.spec_hash, f"{path}.spec_hash")
        if self.quality not in RENDER_QUALITY:
            raise SchemaError(f"{path}.quality: {self.quality!r} not in {tuple(RENDER_QUALITY)}")
        if not self.views:
            raise SchemaError(f"{path}.views: empty")
        for i, v in enumerate(self.views):
            v.validate(f"{path}.views[{i}]")
        if len(set(self.keys)) != len(self.views):
            raise SchemaError(f"{path}.views: duplicate view keys {self.keys}")
        _json_ok(self.meta, f"{path}.meta")

    def to_dict(self) -> dict[str, Any]:
        return {"spec_hash": self.spec_hash, "quality": self.quality, "views": [v.to_dict() for v in self.views],
                "blend": self.blend, "tile": self.tile, "meta": _plain(self.meta)}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], *, validate: bool = True, path: str = "render") -> RenderResult:
        _keys(d, ("spec_hash", "quality", "views", "blend", "tile", "meta"), path, ("spec_hash", "quality", "views"))
        r = cls(spec_hash=d["spec_hash"], quality=d["quality"],
                views=tuple(ViewRender.from_dict(v, f"{path}.views[{i}]") for i, v in enumerate(d["views"])),
                blend=d.get("blend"), tile=d.get("tile"), meta=dict(d.get("meta", {})))
        if validate:
            r.validate(path)
        return r


_EDIT_PARAMS: Mapping[str, tuple[frozenset[str], frozenset[str]]] = MappingProxyType({
    "recolor": (frozenset({"dh", "ds", "dv"}), frozenset()),
    "material_swap": (frozenset({"mat"}), frozenset({"mat"})),
    "asset_swap": (frozenset({"asset"}), frozenset({"asset"})),
    "relight": (frozenset({"d_ceiling_cct_K", "ceiling_W_mult", "window_W_mult", "lamps_on", "hdri"}), frozenset()),
    "add": (frozenset({"type", "placement", "slot", "mat"}), frozenset()),
    "remove": (frozenset(), frozenset()),
    "relayout": (frozenset({"var", "value", "knob", "delta", "seed"}), frozenset()),
})


@dataclass(frozen=True)
class EditOp:

    op: str
    target: str
    params: Mapping[str, JSONValue] = field(default_factory=dict)
    label: str | None = None

    def __post_init__(self) -> None:
        _set(self, "params", _freeze(self.params))

    def validate(self, spec: SceneSpec | None = None, path: str = "edit") -> None:
        if self.op not in EDIT_OPS:
            raise SchemaError(f"{path}.op: {self.op!r} not in {EDIT_OPS}")
        allowed, required = _EDIT_PARAMS[self.op]
        p = set(self.params)
        if p - allowed or required - p:
            raise SchemaError(f"{path}.params: {sorted(p)} invalid for {self.op} (allowed {sorted(allowed)}, "
                              f"required {sorted(required)})")
        _json_ok(self.params, f"{path}.params")
        op, t = self.op, self.target
        if op == "recolor":
            ok, need = is_eid(t), bool(p)
        elif op == "material_swap":
            ok, need = t in SURFACE_EIDS, True
            _str(self.params["mat"], f"{path}.params.mat", _MAT_RX)
        elif op == "asset_swap":
            ok, need = is_eid(t) and t not in SURFACE_EIDS, True
            _str(self.params["asset"], f"{path}.params.asset", _ASSET_RX)
        elif op == "relight":
            ok, need = t == "lighting", bool(p)
        elif op == "add":
            if t == "rug":
                ok, need = p == {"mat"}, True
                if ok:
                    _str(self.params["mat"], f"{path}.params.mat", _MAT_RX)
            else:
                ok = t == "room" or (is_eid(t) and t not in SURFACE_EIDS)
                need = "type" in p and "mat" not in p
                if need:
                    _str(self.params["type"], f"{path}.params.type", _IDENT_RX)
                if "placement" in p and self.params["placement"] not in PLACEMENTS:
                    raise SchemaError(f"{path}.params.placement: not in {PLACEMENTS}")
        elif op == "remove":
            ok, need = is_eid(t) and t not in ("wall", "floor"), True
        else:
            forms = ({"var", "value"}, {"knob", "delta"}, {"seed"})
            ok, need = t == "layout", p in forms
            if "knob" in p and self.params["knob"] not in KNOB_BOUNDS:
                raise SchemaError(f"{path}.params.knob: not in {tuple(KNOB_BOUNDS)}")
        if not ok:
            raise SchemaError(f"{path}.target: {t!r} is not a valid target for {op}")
        if not need:
            raise SchemaError(f"{path}.params: {sorted(p)} is not a valid parameter set for {op}")
        if spec is not None and is_eid(t) and t not in spec.element_eids() and not (op == "add" and t == "rug"):
            raise SchemaError(f"{path}.target: {t!r} is not an element of the spec")

    def to_dict(self) -> dict[str, Any]:
        return {"op": self.op, "target": self.target, "params": _plain(self.params), "label": self.label}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], path: str = "edit") -> EditOp:
        _keys(d, ("op", "target", "params", "label"), path, ("op", "target"))
        return cls(op=_str(d["op"], f"{path}.op"), target=_str(d["target"], f"{path}.target"),
                   params=dict(d.get("params", {})), label=d.get("label"))


@dataclass(frozen=True)
class Constraints:

    removed_types: tuple[str, ...] = ()
    added_types: tuple[str, ...] = ()
    locked_eids: tuple[str, ...] = ()
    excluded_assets: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for k in ("removed_types", "added_types", "locked_eids", "excluded_assets"):
            _set(self, k, tuple(getattr(self, k)))

    def validate(self, path: str = "constraints") -> None:
        for k in ("removed_types", "added_types"):
            for x in getattr(self, k):
                _str(x, f"{path}.{k}", _IDENT_RX)
        clash = set(self.removed_types) & set(self.added_types)
        if clash:
            raise SchemaError(f"{path}: types both added and removed: {sorted(clash)}")
        for x in self.locked_eids:
            if not is_eid(x):
                raise SchemaError(f"{path}.locked_eids: invalid eid {x!r}")
        for x in self.excluded_assets:
            _str(x, f"{path}.excluded_assets", _ASSET_RX)

    def to_dict(self) -> dict[str, Any]:
        return {k: list(getattr(self, k)) for k in ("removed_types", "added_types", "locked_eids", "excluded_assets")}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], path: str = "constraints") -> Constraints:
        ks = ("removed_types", "added_types", "locked_eids", "excluded_assets")
        _keys(d, ks, path)
        c = cls(**{k: tuple(d.get(k, ())) for k in ks})
        c.validate(path)
        return c


@dataclass(frozen=True)
class Tile:

    spec: SceneSpec
    layout: Layout
    render: RenderResult | None = None
    focus_eid: str | None = None
    edits: tuple[EditOp, ...] = ()

    def __post_init__(self) -> None:
        _set(self, "edits", tuple(self.edits))

    def validate(self, path: str = "tile") -> None:
        self.spec.validate(f"{path}.spec")
        self.layout.validate(self.spec, f"{path}.layout")
        if self.render is not None:
            self.render.validate(f"{path}.render")
            if self.render.spec_hash != self.layout.spec_hash:
                raise SchemaError(f"{path}.render.spec_hash: render is of a different spec")
        if self.focus_eid is not None and self.focus_eid not in self.spec.element_eids(self.layout):
            raise SchemaError(f"{path}.focus_eid: {self.focus_eid!r} is not a placed element")
        for i, e in enumerate(self.edits):
            e.validate(path=f"{path}.edits[{i}]")

    def to_dict(self) -> dict[str, Any]:
        return {"spec": self.spec.to_dict(), "layout": self.layout.to_dict(),
                "render": None if self.render is None else self.render.to_dict(), "focus_eid": self.focus_eid,
                "edits": [e.to_dict() for e in self.edits]}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], path: str = "tile") -> Tile:
        _keys(d, ("spec", "layout", "render", "focus_eid", "edits"), path, ("spec", "layout"))
        return cls(spec=SceneSpec.from_dict(d["spec"], validate=False, path=f"{path}.spec"),
                   layout=Layout.from_dict(d["layout"], validate=False, path=f"{path}.layout"),
                   render=None if d.get("render") is None else
                   RenderResult.from_dict(d["render"], validate=False, path=f"{path}.render"),
                   focus_eid=d.get("focus_eid"),
                   edits=tuple(EditOp.from_dict(e, f"{path}.edits[{i}]") for i, e in enumerate(d.get("edits", []))))


@dataclass(frozen=True)
class Slate:

    tiles: tuple[Tile, ...]
    incumbent: int
    round: int
    kind: str = "global"
    meta: Mapping[str, JSONValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _set(self, "tiles", tuple(self.tiles))
        _set(self, "meta", _freeze(self.meta))

    @property
    def incumbent_tile(self) -> Tile:
        return self.tiles[self.incumbent]

    def validate(self, path: str = "slate") -> None:
        if len(self.tiles) != SLATE_SIZE:
            raise SchemaError(f"{path}.tiles: expected {SLATE_SIZE} tiles, got {len(self.tiles)}")
        if not 0 <= _int(self.incumbent, f"{path}.incumbent") < SLATE_SIZE:
            raise SchemaError(f"{path}.incumbent: out of range")
        if _int(self.round, f"{path}.round") < 1:
            raise SchemaError(f"{path}.round: must be >= 1")
        if self.kind not in ("global", "local"):
            raise SchemaError(f"{path}.kind: {self.kind!r} not in ('global', 'local')")
        shells = {t.spec.room.shell for t in self.tiles}
        if len(shells) != 1:
            raise SchemaError(f"{path}.tiles: tiles use different shells")
        for i, t in enumerate(self.tiles):
            t.validate(f"{path}.tiles[{i}]")
        _json_ok(self.meta, f"{path}.meta")

    def to_dict(self) -> dict[str, Any]:
        return {"tiles": [t.to_dict() for t in self.tiles], "incumbent": self.incumbent, "round": self.round,
                "kind": self.kind, "meta": _plain(self.meta)}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], *, validate: bool = True, path: str = "slate") -> Slate:
        _keys(d, ("tiles", "incumbent", "round", "kind", "meta"), path, ("tiles", "incumbent", "round"))
        s = cls(tiles=tuple(Tile.from_dict(t, f"{path}.tiles[{i}]") for i, t in enumerate(d["tiles"])),
                incumbent=d["incumbent"], round=d["round"], kind=d.get("kind", "global"),
                meta=dict(d.get("meta", {})))
        if validate:
            s.validate(path)
        return s

    def to_json(self, indent: int | None = None) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    @classmethod
    def from_json(cls, text: str, *, validate: bool = True) -> Slate:
        return cls.from_dict(json.loads(text), validate=validate)


@dataclass(frozen=True)
class Click:

    eid: str
    polarity: int


@dataclass(frozen=True)
class Feedback:

    best: int
    worst: int | None = None
    clicks: tuple[Click, ...] = ()
    critique: str | None = None

    def __post_init__(self) -> None:
        _set(self, "clicks", tuple(c if isinstance(c, Click) else Click(c[0], c[1]) for c in self.clicks))

    def validate(self, slate: Slate | None = None, path: str = "feedback") -> None:
        if not 0 <= _int(self.best, f"{path}.best") < SLATE_SIZE:
            raise SchemaError(f"{path}.best: out of range")
        if self.worst is not None:
            if not 0 <= _int(self.worst, f"{path}.worst") < SLATE_SIZE or self.worst == self.best:
                raise SchemaError(f"{path}.worst: must be another tile index")
        if len(self.clicks) > MAX_CLICKS:
            raise SchemaError(f"{path}.clicks: at most {MAX_CLICKS}")
        eids = [c.eid for c in self.clicks]
        if len(set(eids)) != len(eids):
            raise SchemaError(f"{path}.clicks: an element is clicked twice")
        for i, c in enumerate(self.clicks):
            if not is_eid(c.eid):
                raise SchemaError(f"{path}.clicks[{i}].eid: invalid eid {c.eid!r}")
            if c.polarity not in (1, -1) or isinstance(c.polarity, bool):
                raise SchemaError(f"{path}.clicks[{i}].polarity: must be +1 or -1")
        if self.critique is not None:
            if not isinstance(self.critique, str) or not self.critique.strip():
                raise SchemaError(f"{path}.critique: use None for no critique")
            if word_count(self.critique) > MAX_CRITIQUE_WORDS:
                raise SchemaError(f"{path}.critique: more than {MAX_CRITIQUE_WORDS} words")
        if slate is not None:
            picked = slate.tiles[self.best]
            placed = set(picked.spec.element_eids(picked.layout))
            for i, c in enumerate(self.clicks):
                if c.eid not in placed:
                    raise SchemaError(f"{path}.clicks[{i}].eid: {c.eid!r} is not in the picked room")

    def to_dict(self) -> dict[str, Any]:
        return {"best": self.best, "worst": self.worst, "clicks": [[c.eid, c.polarity] for c in self.clicks],
                "critique": self.critique}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], *, validate: bool = True, path: str = "feedback") -> Feedback:
        _keys(d, ("best", "worst", "clicks", "critique"), path, ("best",))
        clicks = d.get("clicks", [])
        if not isinstance(clicks, list) or not all(isinstance(c, (list, tuple)) and len(c) == 2 for c in clicks):
            raise SchemaError(f"{path}.clicks: expected a list of [eid, polarity]")
        f = cls(best=d["best"], worst=d.get("worst"), clicks=tuple(Click(c[0], c[1]) for c in clicks),
                critique=d.get("critique"))
        if validate:
            f.validate(path=path)
        return f

    def to_json(self) -> str:
        return json.dumps(self.to_dict())

    @classmethod
    def from_json(cls, text: str, *, validate: bool = True) -> Feedback:
        return cls.from_dict(json.loads(text), validate=validate)


@dataclass(frozen=True)
class PayloadTile:

    spec: SceneSpec
    layout: Layout
    render: RenderResult
    focus_eid: str

    def to_dict(self) -> dict[str, Any]:
        return {"spec": self.spec.to_dict(), "layout": self.layout.to_dict(), "render": self.render.to_dict(),
                "focus_eid": self.focus_eid}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], path: str = "tile") -> PayloadTile:
        _keys(d, ("spec", "layout", "render", "focus_eid"), path, ("spec", "layout", "render", "focus_eid"))
        return cls(spec=SceneSpec.from_dict(d["spec"], validate=False, path=f"{path}.spec"),
                   layout=Layout.from_dict(d["layout"], validate=False, path=f"{path}.layout"),
                   render=RenderResult.from_dict(d["render"], validate=False, path=f"{path}.render"),
                   focus_eid=_str(d["focus_eid"], f"{path}.focus_eid"))


@dataclass(frozen=True)
class RoundPayload:

    session_id: str
    user_id: str
    round: int
    tiles: tuple[PayloadTile, ...]

    def __post_init__(self) -> None:
        _set(self, "tiles", tuple(self.tiles))

    @classmethod
    def from_slate(cls, slate: Slate, session_id: str, user_id: str) -> RoundPayload:
        tiles = []
        for i, t in enumerate(slate.tiles):
            if t.render is None or t.focus_eid is None:
                raise SchemaError(f"slate.tiles[{i}]: must be rendered and have a focus eid before sending")
            tiles.append(PayloadTile(spec=t.spec, layout=t.layout, render=t.render, focus_eid=t.focus_eid))
        return cls(session_id=session_id, user_id=user_id, round=slate.round, tiles=tuple(tiles))

    def validate(self, path: str = "payload") -> None:
        _str(self.session_id, f"{path}.session_id")
        _str(self.user_id, f"{path}.user_id")
        if _int(self.round, f"{path}.round") < 1:
            raise SchemaError(f"{path}.round: must be >= 1")
        if len(self.tiles) != SLATE_SIZE:
            raise SchemaError(f"{path}.tiles: expected {SLATE_SIZE}")
        for i, t in enumerate(self.tiles):
            Tile(t.spec, t.layout, t.render, t.focus_eid).validate(f"{path}.tiles[{i}]")

    def to_dict(self) -> dict[str, Any]:
        return {"session_id": self.session_id, "user_id": self.user_id, "round": self.round,
                "tiles": [t.to_dict() for t in self.tiles]}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], *, validate: bool = True, path: str = "payload") -> RoundPayload:
        _keys(d, ("session_id", "user_id", "round", "tiles"), path, ("session_id", "user_id", "round", "tiles"))
        p = cls(session_id=d["session_id"], user_id=d["user_id"], round=d["round"],
                tiles=tuple(PayloadTile.from_dict(t, f"{path}.tiles[{i}]") for i, t in enumerate(d["tiles"])))
        if validate:
            p.validate(path)
        return p

    def to_json(self) -> str:
        return json.dumps(self.to_dict())

    @classmethod
    def from_json(cls, text: str, *, validate: bool = True) -> RoundPayload:
        return cls.from_dict(json.loads(text), validate=validate)


@dataclass(frozen=True)
class Outcome:

    session_id: str
    user_id: str
    round: int
    rating: int
    pick_probs: tuple[float, ...] | None = None
    meta: Mapping[str, JSONValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.pick_probs is not None:
            _set(self, "pick_probs", tuple(float(x) for x in self.pick_probs))
        _set(self, "meta", _freeze(self.meta))

    def validate(self, path: str = "outcome") -> None:
        _str(self.session_id, f"{path}.session_id")
        _str(self.user_id, f"{path}.user_id")
        _int(self.round, f"{path}.round")
        lo, hi = RATING_RANGE
        if not lo <= _int(self.rating, f"{path}.rating") <= hi:
            raise SchemaError(f"{path}.rating: outside {RATING_RANGE}")
        if self.pick_probs is not None:
            if len(self.pick_probs) != SLATE_SIZE or any(p < 0 for p in self.pick_probs) \
                    or abs(sum(self.pick_probs) - 1) > 1e-4:
                raise SchemaError(f"{path}.pick_probs: expected {SLATE_SIZE} probabilities summing to 1")
        _json_ok(self.meta, f"{path}.meta")

    def to_dict(self) -> dict[str, Any]:
        return {"session_id": self.session_id, "user_id": self.user_id, "round": self.round, "rating": self.rating,
                "pick_probs": None if self.pick_probs is None else list(self.pick_probs), "meta": _plain(self.meta)}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], *, validate: bool = True, path: str = "outcome") -> Outcome:
        _keys(d, ("session_id", "user_id", "round", "rating", "pick_probs", "meta"), path,
              ("session_id", "user_id", "round", "rating"))
        pp = d.get("pick_probs")
        if pp is not None:
            if not isinstance(pp, (list, tuple)):
                raise SchemaError(f"{path}.pick_probs: expected a list")
            pp = tuple(_num(x, f"{path}.pick_probs") for x in pp)
        o = cls(session_id=d["session_id"], user_id=d["user_id"], round=d["round"], rating=d["rating"],
                pick_probs=pp, meta=dict(d.get("meta", {})))
        if validate:
            o.validate(path)
        return o


@dataclass(frozen=True)
class SceneResult:

    spec: SceneSpec
    layout: Layout
    render: RenderResult | None = None
    blend: str | None = None
    log: Mapping[str, JSONValue] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _set(self, "log", _freeze(self.log))

    def validate(self, path: str = "result") -> None:
        self.spec.validate(f"{path}.spec")
        self.layout.validate(self.spec, f"{path}.layout")
        if self.render is not None:
            self.render.validate(f"{path}.render")
            if self.render.spec_hash != self.layout.spec_hash:
                raise SchemaError(f"{path}.render.spec_hash: render is of a different spec")
        _json_ok(self.log, f"{path}.log")

    def to_dict(self) -> dict[str, Any]:
        return {"spec": self.spec.to_dict(), "layout": self.layout.to_dict(),
                "render": None if self.render is None else self.render.to_dict(), "blend": self.blend,
                "log": _plain(self.log)}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], *, validate: bool = True, path: str = "result") -> SceneResult:
        _keys(d, ("spec", "layout", "render", "blend", "log"), path, ("spec", "layout"))
        r = cls(spec=SceneSpec.from_dict(d["spec"], validate=False, path=f"{path}.spec"),
                layout=Layout.from_dict(d["layout"], validate=False, path=f"{path}.layout"),
                render=None if d.get("render") is None else
                RenderResult.from_dict(d["render"], validate=False, path=f"{path}.render"),
                blend=d.get("blend"), log=dict(d.get("log", {})))
        if validate:
            r.validate(path)
        return r

    def to_json(self, indent: int | None = None) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    @classmethod
    def from_json(cls, text: str, *, validate: bool = True) -> SceneResult:
        return cls.from_dict(json.loads(text), validate=validate)


def validate_brief(text: str) -> str:
    if not isinstance(text, str) or not text.strip():
        raise SchemaError("brief: empty")
    if word_count(text) > MAX_BRIEF_WORDS:
        raise SchemaError(f"brief: more than {MAX_BRIEF_WORDS} words")
    return text.strip()
