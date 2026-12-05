from __future__ import annotations

from ... import core
from ...proclib import api as PA
from ...proclib.shelving import spec as SH
from .. import place as PLc, spec as S
from ... import build as RB
from .office import STORE_T, by_height, detach, owned, storage_runs, wall_order, wall_positions, work_groups

SPACE = {"fixed": [("bookshelf", 2), ("coffee_table", 1), ("chair", 1)], "neutral_seats": [("armchair", 2)], "focal": "coffee_table",
         "place": S.Place(anchor="center", along=0.5, grouping="middle", k=1, symmetry=True, facing="focal",
                          spacing="normal")}


def _pp(name: str, reword: dict | None = None) -> dict:
    ps = SH.PARAMS[name]
    return dict(zip(ps.values, ps.descs), **(reword or {}))


FRAME_TEXT = {"cabinet_base": "doors below, shelves without doors above"}


PROC_QUESTIONS = {
    "shelving_configuration": {"category": "shelving", "questions": {
        "height": ("How tall are the shelves?",
                   {"low": "lower than a person's waist", "mid": "about as tall as a person",
                    "full": "reaching up to the ceiling"},
                   "ours; drawn as a target height (SHELF_H) on the catalogue size column size_h_m, and 'full' as a "
                   "proclib shelving run to the ceiling where no pool asset reaches it"),
        "mount": ("Do the shelves stand on the floor or hang on the wall?",
                  {"floor": "they stand on the floor or are built in from the floor up",
                   "wall": "they hang on the wall, with open floor below them"},
                  "catalogue column 'placement' (floor / wall)"),
        "fill": ("How full are the shelves?", _pp("fill"), "proclib shelving PARAMS fill"),
        "frame": ("How are the shelf units built?", _pp("frame", FRAME_TEXT),
                  "proclib shelving PARAMS frame (one text reworded, FRAME_TEXT)"),
        "book_palette": ("What do the book spines look like?", _pp("book_palette"),
                         "proclib shelving PARAMS book_palette"),
    }},
    "workspace_integration": {"category": "tables", "questions": {
        "work_height": ("At what height do people work at it?",
                        {"seated": "seated, at a usual table height", "standing": "standing, at a raised top"},
                        "ours; drawn as a target height (office.WORK_H) on the catalogue size column size_h_m"),
        "screens": ("Is each work place screened from the others?",
                    {"no": "no, the work places are open", "yes": "yes, low panels screen each work place"},
                    "ours; drawn as procedural side and back panels on the work tables (no pool type)"),
    }},
}

SHELF_ATTR, WORK_ATTR = "shelving_configuration", "workspace_integration"
SHELF_H = {"low": 0.9, "mid": 1.9}
BUILTIN_D, WALL_D, WALL_H, WALL_Z = 0.4, 0.26, 1.0, 1.0
MIN_RUN = 1.2
SCREEN_H, SCREEN_T = 0.45, 0.02
PROC_TYPE = {"builtin": "built_in_shelves", "wall": "wall_shelf_unit"}
NEUTRAL_SCREEN = "#8c8478"


def _proc(spec) -> dict:
    return (spec.proc.params if spec is not None and spec.proc else {}) or {}


def _finish(R, specs, spec):
    cands = [(spec.surfaces or {}).get(spec.field) if spec is not None else None]
    cands += [s.surfaces.get("wood") for s in specs.values() if s.cls == "style" and not s.neutral]
    for f in cands:
        if f and f.get("acg"):
            ms = core.catalog()["mat_by_id"].get(f["acg"], {}).get("mean_srgb")
            return R.M.acg(f["acg"], 1.2, tint=R.P.surf_tint(ms, f.get("tint")))
    return None


def _run_width(spec) -> float:
    from .. import build as OB
    w = 0.0
    for o in spec.objects:
        a = OB.asset(o.uids[0]) if o.uids else None
        if a is not None and o.type in STORE_T:
            w += a["size_w_m"] * o.count
    return w


def _form(spec) -> str | None:
    p = _proc(spec)
    if p.get("mount") == "wall":
        return "wall"
    if p.get("height") == "full":
        return "builtin"
    return None


def PRE_HOOK(R, specs) -> None:
    spec = specs.get(SHELF_ATTR)
    form = _form(spec) if spec is not None else None
    R.lib_form = None
    if form is None:
        return
    p = _proc(spec)
    want = max(MIN_RUN, _run_width(spec) or 2.4)
    d, h, z = (BUILTIN_D, R.H - 0.02, 0.0) if form == "builtin" else (WALL_D, WALL_H, WALL_Z)
    frame = p.get("frame") or "backed"
    if form == "wall" and frame not in ("open", "backed"):
        frame = "backed"
    params = SH.Params(piece=form, contents="books", lights="none", frame=frame,
                       fill=p.get("fill") or "full", book_palette=p.get("book_palette") or "muted")
    fin = _finish(R, specs, spec)
    place = spec.place or S.Place()

    for wall in PLc.view_walls(wall_order(R, place.anchor), z + h):
        w = min(want, R.wall_len(wall) - 0.4)
        while w >= MIN_RUN - 1e-6:
            po = PA.make("shelving", params, (round(w, 3), d, round(h, 3)), int(R.P.seed), R.P, R.M)
            if fin:
                po.mats.update(frame=dict(fin), top=dict(fin), front=dict(fin))
            for s in wall_positions(R, wall, w, place.along):
                x, y, yaw = R.wall_xy(wall, s, d, 0.01)
                kw = {"placement": "wall_mounted"} if form == "wall" else {}


                o = R.proc(po, "shelving", PROC_TYPE[form], x, y, yaw, z, **kw)
                if not R.conflict(o):
                    R.objs.append(o)
                    if not hasattr(R, "open_attr"):
                        R.open_attr = {}
                    R.open_attr[o["id"]] = SHELF_ATTR
                    R.lib_form = {"form": form, "wall": wall, "w": round(w, 3), "id": o["id"]}
                    return
            w -= 0.3
    R.lib_form = {"form": form, "drawn": False}


def _screens(R, specs, tables) -> int:
    fin = _finish(R, specs, None) or {"rgb": RB.rgb(NEUTRAL_SCREEN), "rough": 0.8}
    n = 0
    for t in tables:
        w, d, h = t["size"]
        parts = core.Parts()
        m = parts.mat("screen", **fin)
        parts.box([0.0, d / 2 - SCREEN_T / 2, SCREEN_H / 2], [w, SCREEN_T, SCREEN_H], m)
        for sx in (-1, 1):
            parts.box([sx * (w / 2 - SCREEN_T / 2), 0.0, SCREEN_H / 2], [SCREEN_T, d, SCREEN_H], m)
        o = R.proc(parts, "screen", "room_divider", t["x"], t["y"], t["yaw"], round(t["z"] + h, 4), on=t["id"])
        if R.put(o) is not None:
            R.open_attr[o["id"]] = WORK_ATTR
            n += 1
    return n


def HOOK(R, specs) -> None:
    spec = specs.get(SHELF_ATTR)
    tr = {"form": getattr(R, "lib_form", None)}
    pool = owned(R, {SHELF_ATTR}, STORE_T)
    if not pool and spec is not None and not spec.neutral:


        pool = owned(R, {"room"}, ("bookshelf",))
        tr["room_pieces"] = len(pool)
    lf = getattr(R, "lib_form", None) or {}
    if lf.get("id"):
        rm = [o for o in pool if o.get("type") in ("bookshelf", "shelf")]
        detach(R, rm)
        tr["replaced"] = len(rm)
    elif pool:
        hb = _proc(spec).get("height")
        if hb in SHELF_H:
            detach(R, pool)
            pool = [by_height(R, o, spec, SHELF_H[hb]) for o in pool]
        tr["shelves"] = storage_runs(R, specs, SHELF_ATTR, pool)
    tr["work"] = work_groups(R, specs, WORK_ATTR, extra_owner="room", extra_tables=(), extra_seats=("chair",))
    if _proc(specs.get(WORK_ATTR)).get("screens") == "yes":
        tables = owned(R, {WORK_ATTR}, ("desk", "dining_table", "reception_desk", "kids_table", "console_table"))
        tr["screens"] = _screens(R, specs, tables)
    R.room_hook = tr
