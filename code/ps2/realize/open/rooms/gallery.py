from __future__ import annotations

from ... import build as B, core
from .. import place as PLc, spec as S

SPACE = {"fixed": [], "neutral_seats": [], "focal": None,
         "place": S.Place(anchor="center", along=0.5, grouping="middle", k=1, symmetry=True, facing="out",
                          spacing="normal")}

_COUNT_TEXT = {"none": "none: it names or implies no such panel", "one": "one such panel", "two": "two such panels",
               "three_four": "three or four such panels", "five_plus": "five or more such panels"}
PROC_QUESTIONS = {
    "display_fixtures": {
        "category": "panelling",
        "questions": {
            "free_panels": ("How many self-supporting flat wall panels does it name or imply, standing on the floor "
                            "inside the room away from its walls, for showing art on?",
                            {k: _COUNT_TEXT[k] for k in S.COUNT_BINS},
                            "count bins of open/spec.py COUNT_BINS (ours); the panel is proclib panelling PARAMS "
                            "kind 'panels' standing free (ours)"),
        },
    },
}

PANEL = (2.0, 0.12, 2.4)
MAX_PANELS = 4
PLINTH = (0.5, 0.5, 0.9)
PLINTH_Y = 1.5
MAX_PLINTHS = 6
SUPPORT_SURFACES = ("table", "shelf", "counter")

SUPPORT_TYPES = S.TYPE_GROUPS["tables"] + ("sideboard", "tv_stand", "dresser", "bookshelf", "shelf", "cabinet",
                                           "display_case")
WALL = 2


def _attr_of(R, o, attr):
    if o is not None:
        if not hasattr(R, "open_attr"):
            R.open_attr = {}
        R.open_attr[o["id"]] = attr


def panel_count(spec) -> int:
    if spec is None or spec.neutral or spec.proc is None:
        return 0
    b = (spec.proc.params or {}).get("free_panels")
    return min(MAX_PANELS, S.COUNT_BINS.get(b, 0))


def plinth_count(specs) -> int:
    small = sum(o.count for s in specs.values() if not s.neutral
                for o in list(s.objects) + list(s.light.fixtures if s.light else []) if o.surface in SUPPORT_SURFACES)
    named = sum(o.count for s in specs.values() if not s.neutral for o in s.objects if o.type in SUPPORT_TYPES)
    return max(0, min(MAX_PLINTHS, small) - named) if small else 0


def _plinths(R, specs) -> None:
    k = plinth_count(specs)
    w, d, h = PLINTH
    col = B.rgb(R.P.wall_hex)
    for i in range(k):
        p = core.Parts()
        p.mat("m", rgb=col, rough=0.85)
        p.box([0.0, 0.0, h / 2], [w, d, h], "m")
        x = R.W * (i + 1) / (k + 1)
        placed = None
        for dy in (0.0, -0.5, 0.5, -1.0):
            o = R.proc(p, "plinth", "pedestal", x, R.D - PLINTH_Y + dy, 0.0)
            if not R.conflict(o):
                placed = R.put(o)
                break
        if placed is None:
            R.dropped.append(f"plinth_{i + 1}:no_valid_position")
            continue
        _attr_of(R, placed, "room")
        PLc.add_top(R, placed, "table")


def pre_hook(R, specs) -> None:
    disp = next((s for s in specs.values() if s.cls == "display"), None)
    n = panel_count(disp)
    if n <= 0:
        _plinths(R, specs)
        return
    edge = disp.place is not None and disp.place.grouping == "edge" and disp.place.anchor != "center"
    Lp, t, h = PANEL
    col = B.rgb(R.P.wall_hex)
    for i in range(n):
        x = R.W * (i + 1) / (n + 1)
        y = R.D - 0.6 - Lp / 2 if edge else R.D / 2
        p = core.Parts()
        p.mat("m", rgb=col, rough=0.9)
        p.box([0.0, 0.0, h / 2], [t, Lp, h], "m")
        placed = None
        for dy in (0.0, -0.4, 0.4, -0.8):
            o = R.proc(p, "free_panel", "room_divider", x, y + dy, 0.0)
            if not R.conflict(o):
                placed = R.put(o)
                break
        if placed is None:
            R.dropped.append(f"free_panel_{i + 1}:no_valid_position")
        _attr_of(R, placed, disp.attr)
    _plinths(R, specs)


HOOK = None
PRE_HOOK = pre_hook
