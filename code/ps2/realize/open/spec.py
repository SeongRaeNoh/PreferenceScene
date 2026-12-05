from __future__ import annotations

import copy
import re
from dataclasses import asdict, dataclass, field
from typing import Any

FORMAT = "open-spec/1"
NEUTRAL_LABEL = "Realizer default"
VOICES = ("user_wants",)
HEX_RE = re.compile(r"#[0-9a-f]{6}")


SURFACES = ("floor", "table", "shelf", "wall", "sill", "counter", "ceiling")
PLACEMENT_SURFACE = {"floor": "floor", "wall": "wall", "ceiling": "ceiling", "onObject": "table"}
ANCHORS = ("wall_back", "wall_left", "wall_right", "wall_window", "center")
GROUPINGS = ("edge", "middle")
FACINGS = ("each_other", "focal", "wall", "out")
SPACINGS = ("tight", "normal", "loose")
COUNT_BINS = {"none": 0, "one": 1, "two": 2, "three_four": 3, "five_plus": 5}


COUNT_VALUES = dict(COUNT_BINS, some=2)
SIZE_BINS = {"small": 0.8, "standard": 1.0, "large": 1.25}


GROUP_SIZES = {"one": 1, "two": 2, "three_four": 3, "five_nine": 6, "ten_plus": 15}
SIZE_MIX = ("same", "mixed")
PLACE_OPTIONAL = ("n", "mix")
CCT_BINS = (2700, 3000, 3500, 4000, 5000, 6500)
POWERS = ("low", "mid", "high")
DAYLIGHTS = ("low", "mid", "high")


TIMES = ("day", "dusk", "night")
SOURCES = ("daylight", "electric")

WINDOW_FORMS = ("none", "curtain", "blind", "shade", "shutter")
RISES = ("fold", "roll")
OPACITIES = ("sheer", "light", "blackout")
LENGTHS = ("sill", "floor")
COVERS = ("paint", "material", "relief", "pattern", "panels", "image")
PATTERNS = ("stripes", "checker", "diamond", "dots", "herringbone", "mosaic", "grid", "weave", "botanical")
LAMP_TYPES = ("ceiling_lamp", "wall_lamp", "table_lamp", "floor_lamp")
HIDDEN_LIGHTS = ("cove", "picture")
PLACE_PARAMS = ("anchor", "along", "grouping", "k", "symmetry", "facing", "spacing")


TYPE_GROUPS = {
    "seats": ("sofa", "armchair", "chair", "ottoman", "bench", "stool", "bean_bag", "rocking_chair", "office_chair",
              "kids_chair", "high_chair"),
    "tables": ("coffee_table", "side_table", "console_table", "dining_table", "desk", "kids_table", "nightstand",
               "reception_desk", "pedestal"),
    "storage": ("bookshelf", "shelf", "cabinet", "dresser", "sideboard", "tv_stand", "wardrobe", "chest_trunk",
                "file_cabinet", "display_case", "shoe_rack", "magazine_rack", "toy_box", "coat_rack", "kitchen_cabinet"),
    "beds": ("bed", "bunk_bed", "crib"),
    "decor": ("vase", "plant", "flowers", "sculpture", "painting", "tabletop_decor", "books", "candle", "basket",
              "globe", "wall_clock", "grandfather_clock", "mirror", "cushion", "board", "easel", "toy", "rocking_horse"),
    "tabletop": ("tableware", "cookware", "candle", "flowers", "vase"),
    "lamps": LAMP_TYPES,
    "devices": ("tv", "computer", "printer", "speaker", "piano", "fan", "small_appliance", "coffee_machine",
                "microwave"),
    "fixtures": ("bathroom_sink", "bathtub", "toilet", "vanity", "towel_rack", "kitchen_sink", "kitchen_island",
                 "fridge", "stove", "range_hood", "washing_machine", "water_dispenser", "laundry_hamper", "radiator",
                 "trash_can"),
    "other": ("curtain", "ladder", "stroller", "room_divider"),


    "ladders": ("ladder",),
    "mirrors": ("mirror",),
    "accents": ("magazine_rack", "side_table", "shelf", "chest_trunk"),
}


POOL_TYPES = (
    "armchair", "basket", "bathroom_sink", "bathtub", "bean_bag", "bed", "bench", "board", "books", "bookshelf",
    "bunk_bed", "cabinet", "candle", "ceiling_lamp", "chair", "chest_trunk", "coat_rack", "coffee_machine",
    "coffee_table", "computer", "console_table", "cookware", "crib", "curtain", "cushion", "desk", "dining_table",
    "display_case", "dresser", "easel", "fan", "file_cabinet", "floor_lamp", "flowers", "fridge", "globe",
    "grandfather_clock", "high_chair", "kids_chair", "kids_table", "kitchen_cabinet", "kitchen_island", "kitchen_sink",
    "ladder", "laundry_hamper", "magazine_rack", "microwave", "mirror", "nightstand", "office_chair", "ottoman",
    "painting", "pedestal", "piano", "plant", "printer", "radiator", "range_hood", "reception_desk", "rocking_chair",
    "rocking_horse", "room_divider", "sculpture", "shelf", "shoe_rack", "side_table", "sideboard", "small_appliance",
    "sofa", "speaker", "stool", "stove", "stroller", "table_lamp", "tabletop_decor", "tableware", "toilet",
    "towel_rack", "toy", "toy_box", "trash_can", "tv", "tv_stand", "vanity", "vase", "wall_clock", "wall_lamp",
    "wardrobe", "washing_machine", "water_dispenser")
assert set(POOL_TYPES) == {t for g in TYPE_GROUPS.values() for t in g} and len(POOL_TYPES) == 90
FURNITURE_GROUPS = ("seats", "tables", "storage", "beds")


CLASSES = {
    "paint": {"owns": ("colours",), "use": None, "place": False},
    "wall_finish": {"owns": ("colours", "surfaces"), "use": "wall", "place": False},
    "floor": {"owns": ("colours", "surfaces"), "use": "floor", "place": False},
    "counter": {"owns": ("colours", "surfaces"), "use": "counter", "place": False},
    "fabric": {"owns": ("colours", "surfaces"), "use": "upholstery", "place": False},
    "finish": {"owns": ("colours", "surfaces"), "use": "furniture", "place": False},
    "style": {"owns": ("style", "colours", "surfaces"), "use": "furniture", "place": False},
    "light": {"owns": ("light",), "use": None, "place": False},
    "window": {"owns": ("window",), "use": "upholstery", "place": False},
    "seating": {"owns": ("objects", "place", "proc"), "use": None, "place": True},
    "arrangement": {"owns": ("place", "proc"), "use": None, "place": True},
    "decor": {"owns": ("objects",), "use": None, "place": False},
    "art": {"owns": ("objects", "surfaces"), "use": "wall", "place": False},
    "tabletop": {"owns": ("objects", "proc", "colours"), "use": None, "place": False},
    "storage": {"owns": ("objects", "place", "proc", "colours", "surfaces"),
                "use": "furniture", "place": True},
    "beds": {"owns": ("objects", "proc", "colours", "surfaces"), "use": "furniture",
             "place": False},
    "tables": {"owns": ("objects", "place", "proc"), "use": None, "place": True},
    "fixtures": {"owns": ("objects", "proc", "colours", "surfaces"),
                 "use": "furniture", "place": False},
    "display": {"owns": ("objects", "place", "proc"), "use": None, "place": True},
    "activity": {"owns": ("objects", "place"), "use": None,
                 "place": True},
}

KIND_CLASS = {
    "wallcol": ("paint", "wall"), "fwall": ("wall_finish", "feature_wall"), "btile": ("wall_finish", "wall_tiles"),
    "ksplash": ("wall_finish", "backsplash"), "acoustic3": ("wall_finish", "acoustic"), "floor3": ("floor", "floor"),
    "kcounter": ("counter", "counter"), "uphol": ("fabric", "upholstery"), "bedding": ("fabric", "bedding"),
    "kcab": ("finish", "cabinet_fronts"), "finish3": ("finish", "furniture"), "fstyle": ("style", "furniture"),
    "light3": ("light", "light"), "window3": ("window", "window"), "decor3": ("decor", "decor"),
    "access3": ("decor", "decor"), "walldeco3": ("art", "wall_decor"), "art3": ("art", "art"),
    "seating": ("seating", "seats"), "dr_seating": ("seating", "seats"), "libseat3": ("seating", "seats"),
    "wrseat3": ("seating", "seats"), "oseat3": ("seating", "seats"), "gseat3": ("seating", "seats"),
    "kdining": ("seating", "seats"), "layout": ("arrangement", "layout"), "bedlayout": ("arrangement", "layout"),
    "arrange3": ("arrangement", "layout"), "hang3": ("arrangement", "hanging"), "klayout": ("arrangement", "layout"),
    "activity3": ("activity", "activity"), "bvan": ("fixtures", "vanity"), "bshower": ("fixtures", "shower"),
    "bmirror": ("fixtures", "mirror"), "bsto": ("storage", "storage"), "storage3": ("storage", "storage"),
    "ostore3": ("storage", "storage"), "dr_storage": ("storage", "storage"), "shelving3": ("storage", "shelving"),
    "kupper": ("storage", "upper_cabinets"), "bedframe": ("beds", "bed"), "bedtype": ("beds", "bed"),
    "odesk3": ("tables", "desk"), "work3": ("tables", "desk"), "dr_table": ("tables", "table"),
    "display3": ("display", "display"), "dr_setting": ("tabletop", "table_setting"),
}

OWNER = {
    "bathroom": {"wall_tile": "btile", "wall_color": "wallcol", "flooring_type": "floor3", "vanity_layout": "bvan",
                 "shower_configuration": "bshower", "storage_solution": "bsto", "mirror_type": "bmirror",
                 "lighting_scheme": "light3", "window_treatment": "window3", "decor_theme": "decor3"},
    "bedroom": {"wall_color": "wallcol", "feature_wall": "fwall", "flooring_type": "floor3",
                "bed_frame_material": "bedframe", "bedding": "bedding", "storage_solution": "storage3",
                "furniture_layout": "bedlayout", "lighting_scheme": "light3", "window_treatment": "window3",
                "decor_theme": "decor3"},
    "children_room": {"feature_wall": "fwall", "wall_color": "wallcol", "flooring_type": "floor3", "bed_type": "bedtype",
                      "furniture_finish": "finish3", "storage_solution": "storage3", "activity_zone": "activity3",
                      "lighting_scheme": "light3", "window_treatment": "window3", "decor_theme": "decor3"},
    "dining_room": {"wall_color": "wallcol", "feature_wall": "fwall", "flooring_type": "floor3",
                    "lighting_scheme": "light3", "furniture_style": "fstyle", "table_shape": "dr_table",
                    "seating_arrangement": "dr_seating", "storage_solution": "dr_storage",
                    "window_treatment": "window3", "table_setting": "dr_setting"},
    "gallery": {"hanging_style": "hang3", "art_type": "art3", "wall_color": "wallcol", "feature_wall": "fwall",
                "flooring_type": "floor3", "display_fixtures": "display3", "seating_integration": "gseat3",
                "furniture_arrangement": "arrange3", "lighting_scheme": "light3", "decor_theme": "decor3"},
    "kitchen": {"cabinet_color": "kcab", "upper_cabinets": "kupper", "countertop_material": "kcounter",
                "backsplash_type": "ksplash", "wall_color": "wallcol", "flooring_type": "floor3",
                "spatial_layout": "klayout", "lighting_scheme": "light3", "dining_seating": "kdining",
                "decor_theme": "decor3"},
    "library": {"furniture_style": "fstyle", "wall_color": "wallcol", "feature_wall": "fwall", "flooring_type": "floor3",
                "upholstery": "uphol", "shelving_configuration": "shelving3", "seating_arrangement": "libseat3",
                "workspace_integration": "work3", "lighting_scheme": "light3", "decor_theme": "decor3"},
    "living_room": {"furniture_style": "fstyle", "wall_color": "wallcol", "feature_wall": "fwall", "flooring": "floor3",
                    "upholstery": "uphol", "seating_config": "seating", "layout_type": "layout",
                    "lighting_scheme": "light3", "window_treatment": "window3", "decor_theme": "decor3"},
    "office": {"wall_color": "wallcol", "feature_wall": "fwall", "flooring_type": "floor3", "lighting_scheme": "light3",
               "furniture_style": "fstyle", "desk_type": "odesk3", "storage_solution": "ostore3",
               "seating_area": "oseat3", "window_treatment": "window3", "decor_theme": "decor3"},
    "waiting_room": {"furniture_style": "fstyle", "wall_color": "wallcol", "upholstery": "uphol",
                     "seating_layout": "wrseat3", "flooring_type": "floor3", "lighting_scheme": "light3",
                     "wall_decoration": "walldeco3", "accessory_theme": "access3", "acoustic_treatment": "acoustic3",
                     "window_treatment": "window3"},
}


class SpecError(ValueError):
    pass


def owner(room: str, attr: str) -> tuple[str, str]:
    try:
        return KIND_CLASS[OWNER[room][attr]]
    except KeyError as e:
        raise SpecError(f"{room}.{attr}: no owner entry") from e


def class_types(cls: str) -> tuple[str, ...]:
    if "objects" in CLASSES[cls]["owns"]:
        return POOL_TYPES
    if cls == "light":
        return LAMP_TYPES
    return ()


def is_furniture(t: str) -> bool:
    return any(t in TYPE_GROUPS[g] for g in FURNITURE_GROUPS)


def compose_query(style: dict | None, query: str, t: str) -> str:
    if style and style.get("query") and is_furniture(t):
        return f"{style['query'].strip()}; {query.strip()}"
    return query


@dataclass
class ObjectReq:
    type: str
    count: int
    query: str
    uids: list = field(default_factory=list)
    surface: str = "floor"
    size_cm: list | None = None


@dataclass
class Place:
    anchor: str = "wall_back"
    along: float = 0.5
    grouping: str = "middle"
    k: int = 1
    symmetry: bool = False
    facing: str = "focal"
    spacing: str = "normal"
    rank: dict = field(default_factory=dict)
    n: str | None = None
    mix: str | None = None


@dataclass
class Light:
    cct: int = 3000
    power: str = "mid"
    lamps: bool = True
    daylight: str = "mid"
    fixtures: list = field(default_factory=list)
    hidden: list = field(default_factory=list)
    time: str = "day"
    source: str = "daylight"


@dataclass
class Window:
    form: str = "curtain"
    opacity: str = "light"
    length: str = "floor"
    surface: dict | None = None
    colour: str | None = None
    rise: str = "fold"


@dataclass
class Proc:
    category: str
    params: dict = field(default_factory=dict)


@dataclass
class ComponentSpec:
    attr: str
    cls: str
    field: str
    label: str
    look: str = ""
    voice: str | None = None
    neutral: bool = False
    colours: dict = field(default_factory=dict)
    surfaces: dict = field(default_factory=dict)
    style: dict | None = None
    objects: list = field(default_factory=list)
    place: Place | None = None
    light: Light | None = None
    window: Window | None = None
    proc: Proc | None = None
    format: str = FORMAT


    furn: dict | None = None

    def to_dict(self) -> dict:
        d = asdict(self)
        if d["place"] is not None:
            for k in PLACE_OPTIONAL:
                if d["place"].get(k) is None:
                    d["place"].pop(k, None)
        out = {k: d[k] for k in ("format", "attr", "cls", "field", "label", "look", "voice", "neutral", "colours",
                                 "surfaces", "style", "objects", "place", "light", "window", "proc")}
        if d.get("furn"):
            out["furn"] = d["furn"]
        return out

    @staticmethod
    def from_dict(d: dict) -> "ComponentSpec":
        d = copy.deepcopy(d)
        if d.get("format") != FORMAT:
            raise SpecError(f"format {d.get('format')!r} is not {FORMAT!r}")
        objs = [ObjectReq(**o) for o in d.get("objects") or []]
        lt = d.get("light")
        if lt is not None:
            lt = Light(**dict(lt, fixtures=[ObjectReq(**o) for o in lt.get("fixtures") or []]))
        return ComponentSpec(
            attr=d["attr"], cls=d["cls"], field=d["field"], label=d["label"], look=d.get("look") or "",
            voice=d.get("voice"), neutral=bool(d.get("neutral")), colours=d.get("colours") or {},
            surfaces=d.get("surfaces") or {}, style=d.get("style"), objects=objs,
            place=Place(**d["place"]) if d.get("place") is not None else None, light=lt,
            window=Window(**d["window"]) if d.get("window") is not None else None,
            proc=Proc(**d["proc"]) if d.get("proc") is not None else None,
            furn=d.get("furn") or None)


def is_spec(x: Any) -> bool:
    return isinstance(x, dict) and x.get("format") == FORMAT


def _hex(v, what):
    if not (isinstance(v, str) and HEX_RE.fullmatch(v)):
        raise SpecError(f"{what}: {v!r} is not '#rrggbb' in lower case")


def _obj(o: dict, what: str, types: tuple | None, pool: set | None):
    if set(o) != {"type", "count", "query", "uids", "surface", "size_cm"}:
        raise SpecError(f"{what}: keys {sorted(o)}")
    if types is not None and o["type"] not in types:
        raise SpecError(f"{what}: type {o['type']!r} not allowed for this class")
    if pool is not None and o["type"] not in pool:
        raise SpecError(f"{what}: type {o['type']!r} not a pool type")
    if not (isinstance(o["count"], int) and 0 <= o["count"] <= 12):
        raise SpecError(f"{what}: count {o['count']!r}")
    if o["surface"] not in SURFACES:
        raise SpecError(f"{what}: surface {o['surface']!r} not in {SURFACES}")
    if not isinstance(o["query"], str) or not isinstance(o["uids"], list):
        raise SpecError(f"{what}: query or uids malformed")
    sz = o["size_cm"]
    if sz is not None and not (isinstance(sz, list) and len(sz) == 3 and all(isinstance(v, (int, float)) and v > 0
                                                                          for v in sz)):
        raise SpecError(f"{what}: size_cm {sz!r}")


def validate(d: dict, room: str | None = None, pool_types: set | None = None) -> dict:
    if not is_spec(d):
        raise SpecError(f"not an {FORMAT} dict")
    keys = {"format", "attr", "cls", "field", "label", "look", "voice", "neutral", "colours", "surfaces", "style",
            "objects", "place", "light", "window", "proc"}
    if set(d) - {"furn"} != keys:
        raise SpecError(f"keys {sorted((set(d) - {'furn'}) ^ keys)} differ from the format")
    if d.get("furn") is not None and not (isinstance(d["furn"], dict) and all(
            isinstance(v, dict) and all(isinstance(x, list) and len(x) == 2 for x in v.values())
            for v in d["furn"].values())):
        raise SpecError(f"{d.get('attr')}.furn: not {{category: {{param: [value, p]}}}}")
    a = d["attr"]
    if d["cls"] not in CLASSES:
        raise SpecError(f"{a}: class {d['cls']!r} unknown")
    if room is not None and owner(room, a) != (d["cls"], d["field"]):
        raise SpecError(f"{room}.{a}: class/field {(d['cls'], d['field'])} differ from OWNER {owner(room, a)}")
    if not (isinstance(d["label"], str) and d["label"].strip()):
        raise SpecError(f"{a}: empty label")
    if d["voice"] is not None and d["voice"] not in VOICES:
        raise SpecError(f"{a}: voice {d['voice']!r}")
    owns = set(CLASSES[d["cls"]]["owns"])
    empty = {"colours": {}, "surfaces": {}, "style": None, "objects": [], "place": None, "light": None,
             "window": None, "proc": None}
    for k, e in empty.items():
        if k not in owns and d[k] != e:
            raise SpecError(f"{a}: class {d['cls']} does not own {k!r}")
    for f, h in d["colours"].items():
        _hex(h, f"{a}.colours.{f}")
    for f, s in d["surfaces"].items():
        if set(s) != {"acg", "tint", "cover", "pattern"}:
            raise SpecError(f"{a}.surfaces.{f}: keys {sorted(s)}")
        if s["acg"] is not None and not (isinstance(s["acg"], str) and s["acg"].startswith("acg:")):
            raise SpecError(f"{a}.surfaces.{f}: acg {s['acg']!r}")
        if s["tint"] is not None:
            _hex(s["tint"], f"{a}.surfaces.{f}.tint")
        if s["cover"] not in COVERS:
            raise SpecError(f"{a}.surfaces.{f}: cover {s['cover']!r}")
        if s["pattern"] is not None and s["pattern"] not in PATTERNS:
            raise SpecError(f"{a}.surfaces.{f}: pattern {s['pattern']!r}")
    if d["style"] is not None and set(d["style"]) != {"query"}:
        raise SpecError(f"{a}.style: keys {sorted(d['style'])}")
    types = class_types(d["cls"]) or None
    for i, o in enumerate(d["objects"]):
        _obj(o, f"{a}.objects[{i}]", types, pool_types)
    p = d["place"]
    if p is not None:
        if not (set(Place.__dataclass_fields__) - set(PLACE_OPTIONAL) <= set(p) <= set(Place.__dataclass_fields__)):
            raise SpecError(f"{a}.place: keys {sorted(p)}")
        if p.get("n") is not None and p["n"] not in GROUP_SIZES:
            raise SpecError(f"{a}.place.n: {p['n']!r} not in {tuple(GROUP_SIZES)}")
        if p.get("mix") is not None and p["mix"] not in SIZE_MIX:
            raise SpecError(f"{a}.place.mix: {p['mix']!r} not in {SIZE_MIX}")
        for k, voc in (("anchor", ANCHORS), ("grouping", GROUPINGS), ("facing", FACINGS), ("spacing", SPACINGS)):
            if p[k] not in voc:
                raise SpecError(f"{a}.place.{k}: {p[k]!r} not in {voc}")
        if not (isinstance(p["along"], (int, float)) and 0.0 <= p["along"] <= 1.0):
            raise SpecError(f"{a}.place.along: {p['along']!r}")
        if not (isinstance(p["k"], int) and 1 <= p["k"] <= 3) or not isinstance(p["symmetry"], bool):
            raise SpecError(f"{a}.place: k or symmetry malformed")
        if not isinstance(p["rank"], dict) or set(p["rank"]) - set(PLACE_PARAMS):
            raise SpecError(f"{a}.place.rank: keys {sorted(p['rank'])}")
    lt = d["light"]
    if lt is not None:
        if lt["cct"] not in CCT_BINS or lt["power"] not in POWERS or lt["daylight"] not in DAYLIGHTS or \
                not isinstance(lt["lamps"], bool):
            raise SpecError(f"{a}.light: {lt}")
        for i, o in enumerate(lt["fixtures"]):
            _obj(o, f"{a}.light.fixtures[{i}]", LAMP_TYPES, pool_types)
        hid = lt.get("hidden", [])
        if not (isinstance(hid, list) and all(h in HIDDEN_LIGHTS for h in hid) and len(set(hid)) == len(hid)):
            raise SpecError(f"{a}.light.hidden: {hid!r} not a list of {HIDDEN_LIGHTS}")
        if lt.get("time", "day") not in TIMES or lt.get("source", "daylight") not in SOURCES:
            raise SpecError(f"{a}.light: time {lt.get('time')!r} or source {lt.get('source')!r}")
    w = d["window"]
    if w is not None:
        if w["form"] not in WINDOW_FORMS or w["opacity"] not in OPACITIES or w["length"] not in LENGTHS or \
                w.get("rise", "fold") not in RISES:
            raise SpecError(f"{a}.window: {w}")
        if w["colour"] is not None:
            _hex(w["colour"], f"{a}.window.colour")
        if w["surface"] is not None and set(w["surface"]) - {"acg", "tint"}:
            raise SpecError(f"{a}.window.surface: keys {sorted(w['surface'])}")
    if d["proc"] is not None and (set(d["proc"]) != {"category", "params"} or not isinstance(d["proc"]["params"], dict)):
        raise SpecError(f"{a}.proc: {d['proc']}")
    return d


NEUTRAL_HEX = {"paint": "#e9e5dd", "fabric": "#b9b2a6", "window": "#ece8e0"}
NEUTRAL_FLOOR = "acg:WoodFloor051"


def neutral(room: str, attr: str) -> dict:
    cls, fld = owner(room, attr)
    s = ComponentSpec(attr=attr, cls=cls, field=fld, label=NEUTRAL_LABEL, neutral=True)
    if cls == "paint":
        s.colours = {fld: NEUTRAL_HEX["paint"]}
    elif cls == "floor":
        s.surfaces = {fld: {"acg": NEUTRAL_FLOOR, "tint": None, "cover": "material", "pattern": None}}
    elif cls == "wall_finish":
        s.surfaces = {fld: {"acg": None, "tint": None, "cover": "paint", "pattern": None}}
    elif cls == "fabric":
        s.colours = {fld: NEUTRAL_HEX["fabric"]}
    elif cls == "light":
        s.light = Light()
    elif cls == "window":
        s.window = Window(colour=NEUTRAL_HEX["window"])
    elif CLASSES[cls]["place"]:
        s.place = Place()
    return validate(s.to_dict(), room)
