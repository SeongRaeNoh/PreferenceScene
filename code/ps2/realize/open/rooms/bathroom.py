from __future__ import annotations

from ... import build as B, core
from .. import spec as S
from ._shared import put_pool, skin, surf_mat

YV = 1.5
TILE_Z = 1.2
WET_Z = 2.1
SHOWER_WD = (1.0, 0.9)
WIDTH = {"narrow": 0.6, "standard": 0.8, "wide": 1.1}
NEUTRAL = {"vanity_layout": {"support": "wall", "layout": "doors", "width": "standard"},
           "shower_configuration": {"screen": "glass", "frame": "frameless", "metal": "chrome", "bench": "no"},
           "mirror_type": {"shape": "rect", "orient": "wide", "frame": "thin", "cabinet": "no", "count": "1"}}
TILE_HEX = "#e8e8e6"

_EXTRA = "If the description does not say, choose the option that fits it best."
PROC_QUESTIONS = {
    "vanity_layout": {"category": "fixtures", "questions": {
        "support": ("What holds the basin unit up?",
                    {"wall": "it is fixed to the wall and the floor below it stays clear", "legs": "it stands on legs",
                     "plinth": "a solid base reaches down to the floor"},
                    "proclib storage PARAMS support (legs, plinth; realize/proclib/storage/spec.py:53) plus a "
                    "wall-fixed option (ours)"),
        "layout": ("How is the space under the basin closed?",
                   {"doors": "doors only", "drawers": "drawers only", "mixed": "doors and drawers",
                    "open": "no doors: the space stays open"},
                   "proclib storage PARAMS layout (realize/proclib/storage/spec.py:55); wording of 'open' ours"),
        "width": ("How wide is the basin unit?",
                  {"narrow": "narrow, for one person", "standard": "of usual width",
                   "wide": "wide, across much of the wall"}, "ours")}},
    "shower_configuration": {"category": "fixtures", "questions": {
        "screen": ("What separates the bathing area from the rest of the room?",
                   {"none": "nothing: the bathing area is open", "glass": "a glass panel or a glass door",
                    "curtain": "a fabric curtain"}, "ours (enclosure kinds of shower products)"),
        "frame": ("Is there a frame around any glass of the bathing area?",
                  {"frameless": "bare glass edges", "framed": "the glass sits in thin metal profiles"}, "ours"),
        "metal": ("What metal are the fittings and frames?",
                  {"black": "black metal", "brass": "polished brass", "chrome": "shiny chrome",
                   "brushed_steel": "brushed steel", "aged_bronze": "aged bronze"},
                  "proclib core tokens metal_finish (realize/proclib/core/tokens.py:20); 'black' reworded"),
        "bench": ("Is there a seat or bench in the bathing area?",
                  {"yes": "yes, a seat or bench", "no": "no seat"}, "ours")}},
    "mirror_type": {"category": "art", "questions": {
        "shape": ("What shape is the mirror glass?",
                  {"rect": "a rectangle", "round": "a circle or an oval", "arch": "a rectangle with a rounded top"},
                  "ours (plane shapes)"),
        "orient": ("How are the mirror's proportions?",
                   {"wide": "wider than it is tall", "tall": "taller than it is wide",
                    "square": "about as wide as it is tall"}, "ours"),
        "frame": ("What is around the edge of the mirror?",
                  {"none": "no frame", "thin": "a thin frame", "thick": "a thick or carved frame"}, "ours"),
        "cabinet": ("Is the mirror the door of a wall cabinet?",
                    {"no": "no, the mirror hangs flat on the wall", "yes": "yes, it covers a wall cabinet"}, "ours"),
        "count": ("How many mirrors hang above the basin unit?", {"1": "one", "2": "two", "3": "three or more"},
                  "ours (numbers)")}},
}

SPACE = {"fixed": [], "neutral_seats": [], "focal": None,
         "place": S.Place(anchor="wall_right", along=0.5, grouping="edge", k=1, symmetry=False, facing="wall",
                          spacing="normal")}

METAL_KIND = {"black": "black", "brass": "brass", "chrome": "chrome", "brushed_steel": "steel", "aged_bronze": "gold"}


def _params(specs, attr):
    s = specs.get(attr)
    p = dict(NEUTRAL[attr])
    if s is not None and s.proc is not None:
        p.update({k: v for k, v in s.proc.params.items() if k in p})
    return s, p


def _count(s, t) -> int:
    return sum(o.count for o in (s.objects if s is not None else []) if o.type == t)


def _uids(s, t) -> list:
    return [u for o in (s.objects if s is not None else []) if o.type == t and o.count > 0 for u in o.uids]


def _metal(M, kind):
    try:
        return M.metal(METAL_KIND.get(kind, "chrome"))
    except Exception:
        return M.metal()


def _wet(R, specs, tile):
    s, p = _params(specs, "shower_configuration")
    M = R.M
    metal = _metal(M, p["metal"])
    col = (s.colours.get(s.field) if s is not None and not s.neutral else None) or "#f1eee8"
    tub_uids = _uids(s, "bathtub")
    from ..build import asset
    a = asset(tub_uids[0]) if tub_uids else None
    if a is not None:
        w, d = a["size_w_m"], a["size_d_m"]
        x, y, yaw = R.wall_xy(2, R.W - w / 2 - 0.02, d, 0.02)
        o = R.put(R.aobj(a, "bathtub", x, y, yaw), why="shower_configuration")
        if o is not None:
            R.open_attr = getattr(R, "open_attr", {})
            R.open_attr[o["id"]] = "shower_configuration"
        x1, y0, z_rim = w + 0.04, R.D - d - 0.04, a["size_h_m"]
    else:
        sw, sd = SHOWER_WD
        tray = core.Parts()
        tray.mat("t", **tile)
        tray.box([0, 0, 0.02], [sw, sd, 0.04], "t")
        if p["bench"] == "yes":
            tray.box([0, sd / 2 - 0.2, 0.24], [sw, 0.4, 0.48], "t")
        R.put(R.proc(tray, "shower_tray", "shower", sw / 2, R.D - sd / 2, 0.0))
        x1, y0, z_rim = sw, R.D - sd, 0.04

    f = core.Parts()
    f.mat("m", **metal)
    f.box([0, 0, 1.05], [0.06, 0.04, 0.16], "m")
    f.cyl([0, 0.0, 1.55], 0.012, 0.9, "m")
    f.box([0, -0.12, 2.0], [0.025, 0.24, 0.025], "m")
    f.cyl([0, -0.25, 1.99], 0.12, 0.02, "m")
    R.put(R.proc_wall(f, "shower_fit", "shower", 3, (R.D - y0) / 2, f.bbox()[0][2], gap=0.005, placement="wall_mounted"))

    if p["screen"] != "none":
        sc = core.Parts()
        sc.mat("g", **M.glass())
        sc.mat("m", **metal)
        sc.mat("c", rgb=B.rgb(col), rough=0.95)
        top = 2.0
        if p["screen"] == "glass":
            gw = min(0.8, x1 - 0.05)
            sc.box([0, 0, (z_rim + top) / 2], [gw, 0.01, top - z_rim], "g")
            if p["frame"] == "framed":
                for zz in (z_rim + 0.015, top - 0.015):
                    sc.box([0, 0, zz], [gw, 0.03, 0.03], "m")
                for xx in (-gw / 2, gw / 2):
                    sc.box([xx, 0, (z_rim + top) / 2], [0.03, 0.03, top - z_rim], "m")
            else:
                sc.box([gw / 2 - 0.01, 0.0, top + 0.01], [0.02, 0.02, 0.02], "m")
            cx = gw / 2 + 0.02
        else:
            gw = x1
            sc.cyl([0, 0, top + 0.02], 0.012, gw, "m", ax="x")
            n = 12
            for i in range(n):
                xx = -gw / 2 + gw * (i + 0.5) / n * 0.6
                sc.box([xx, 0.02 if i % 2 else 0.0, (z_rim + 0.15 + top) / 2], [gw / n * 0.65, 0.012, top - z_rim - 0.15],
                       "c", rz=0.5 if i % 2 else -0.5)
            cx = gw / 2
        R.put(R.proc(sc, "shower_screen", "shower", cx, y0 - 0.01, 0.0, sc.bbox()[0][2], ko_ok=True))
    return x1, y0


def _vanity(R, specs, y_max):
    s, p = _params(specs, "vanity_layout")
    M = R.M
    w = min(WIDTH[p["width"]], 2 * (y_max - 0.05 - YV), 2 * (YV - 0.55))
    kind = {"wall": "floating", "legs": "washstand", "plinth": "builtin"}[p["support"]]
    if p["layout"] == "open":
        kind = "console" if p["support"] != "plinth" else "builtin"
    fin = None
    if s is not None and not s.neutral and (s.colours or s.surfaces):
        fin = surf_mat(R, s.surfaces.get(s.field), s.colours.get(s.field), None)
    n = 2 if (_count(s, "bathroom_sink") >= 2 and w >= 0.9) else 1
    parts = B.vanity(M, R.P, kind, w, basins=n, front=fin or M.wood(), top=M.ceramic("#ece9e2"))
    o = R.put(R.proc_wall(parts, "basin_unit", "vanity", 3, R.D - YV, parts.bbox()[0][2], gap=0.01), why="vanity_layout")
    if o is not None:
        R.open_attr = getattr(R, "open_attr", {})
        R.open_attr[o["id"]] = "vanity_layout"
    return w


def _mirror(R, specs, vw):
    s, p = _params(specs, "mirror_type")
    M = R.M
    n = int(p["count"])
    fr_hex = s.colours.get(s.field) if s is not None and not s.neutral else None
    fmat = M.paint(fr_hex, 0.4) if fr_hex else M.metal()
    ratio = {"wide": 0.65, "tall": 1.5, "square": 1.0}[p["orient"]]
    w_all = max(0.4, vw)
    w = (w_all - 0.08 * (n - 1)) / n if n > 1 else w_all * (1.0 if p["orient"] == "wide" else 0.75)
    h = min(1.2, max(0.35, w * ratio))
    fb = {"none": 0.0, "thin": 0.025, "thick": 0.07}[p["frame"]]
    for i in range(n):
        q = core.Parts()
        q.mat("mr", **M.mirror())
        q.mat("fr", **fmat)
        q.mat("cb", **M.paint("#f2f2f0", 0.4))
        dep = 0.012
        if p["cabinet"] == "yes":
            q.box([0, 0.06, h / 2], [w, 0.12, h], "cb")
            dep = 0.13
        if p["shape"] == "round":
            if fb:
                q.sph([0, -dep + 0.008, h / 2], 1.0, "fr", sc=(w / 2 + fb, 0.008, h / 2 + fb))
            q.sph([0, -dep, h / 2], 1.0, "mr", sc=(w / 2, 0.006, h / 2))
        else:
            hb = h if p["shape"] == "rect" else h - w / 2
            if fb:
                q.box([0, -dep + 0.01, hb / 2], [w + 2 * fb, 0.012, hb + 2 * fb], "fr")
            q.box([0, -dep, hb / 2], [w, 0.008, hb], "mr")
            if p["shape"] == "arch":
                if fb:
                    q.cyl([0, -dep + 0.01, hb], w / 2 + fb, 0.012, "fr", ax="y", n=32)
                q.cyl([0, -dep, hb], w / 2, 0.008, "mr", ax="y", n=32)
        off = (i - (n - 1) / 2) * (w + 0.08)
        z = 1.2 + (0.12 * (i % 2) if n == 3 else 0.0)
        z = min(z, R.H - 0.1 - h - fb)
        o = R.put(R.proc_wall(q, "mirror", "mirror", 3, R.D - YV + off, z, gap=0.005, placement="wall_mounted"),
                  why="mirror_type")
        if o is not None:
            R.open_attr = getattr(R, "open_attr", {})
            R.open_attr[o["id"]] = "mirror_type"


def pre_hook(R, specs):
    M = R.M
    if not hasattr(R.P, "metal"):
        R.P.metal = METAL_KIND[_params(specs, "shower_configuration")[1]["metal"]]
    t = specs.get("wall_tile")
    ts = t.surfaces.get(t.field) if t is not None else None
    drawn = t is not None and not t.neutral and ts is not None and ts.get("cover") != "paint"
    tile = surf_mat(R, ts, t.colours.get(t.field) if t is not None else None, M.ceramic(TILE_HEX), True) if drawn \
        else M.ceramic(TILE_HEX)
    x1, y0 = _wet(R, specs, tile)


    skin(R, 2, tile, R.W - x1, R.W, 0.0, WET_Z, "wet_tiles")
    skin(R, 3, tile, 0.0, R.D - y0, 0.0, WET_Z, "wet_tiles")
    if drawn:
        skin(R, 2, tile, 0.0, R.W - x1, 0.0, TILE_Z, "wall_tiles")
        skin(R, 3, tile, R.D - y0, R.D, 0.0, TILE_Z, "wall_tiles")
    vw = _vanity(R, specs, y0)
    _mirror(R, specs, vw)
    put_pool(R, "toilet", "toilet", 2, R.W - (x1 + 0.45))


PRE_HOOK = pre_hook
HOOK = None
