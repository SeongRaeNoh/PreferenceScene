from __future__ import annotations

from ... import build as B, core
from .. import place as PLc, spec as S
from ._shared import _mid_info, free_span, pool_uid, put_pool, skin, surf_mat, windows_on
from . import _shared as SHR

RUN_D, RUN_H = 0.6, 0.9
UP_Z, UP_H, UP_D = 1.45, 0.72, 0.34
ISL_D = 0.9
AISLE = {"tight": 0.9, "normal": 1.05, "loose": 1.25}
RUN_P, RUN_REL = 0.2, 0.5
MIN_RUN = 0.9
NEUTRAL_UP = {"span": "part", "layout": "doors", "fronts": "flat"}
NEUTRAL_METAL = "steel"
FRONT_HEX, TOP_ACG = "#e9e6df", "acg:Marble012"

_LAYOUT = {"doors": "doors only", "drawers": "drawers only", "mixed": "doors and drawers",
           "open": "no doors: the shelves stay visible"}
_FRONTS = {"flat": "plain flat fronts", "shaker": "framed panel fronts", "fluted": "vertical ribbed fronts",
           "cane": "woven cane panels", "glass": "glass doors"}
PROC_QUESTIONS = {"upper_cabinets": {"category": "storage", "questions": {
    "span": ("How much of the wall above the counters is covered by pieces hung on the wall?",
             {"none": "none: nothing hangs on the wall above the counters", "part": "part of that wall",
              "full": "the whole wall above the counters"}, "ours"),
    "layout": ("How are the pieces hung on the wall closed?", _LAYOUT,
               "proclib storage PARAMS layout (realize/proclib/storage/spec.py:55); wording of 'open' ours"),
    "fronts": ("What are the fronts of the cabinets like?", _FRONTS,
               "proclib storage PARAMS fronts (realize/proclib/storage/spec.py:49)")}},

    "spatial_layout": {"category": "storage", "questions": dict(SHR.PROC_SETS["counter_runs"])},
    "dining_seating": {"category": "seating", "questions": dict(SHR.PROC_SETS["built_in_seat"])}}

SPACE = {"fixed": [], "neutral_seats": [], "focal": "dining_table",
         "place": S.Place(anchor="wall_back", along=0.5, grouping="edge", k=1, symmetry=False, facing="focal",
                          spacing="normal")}


def _mats(R, specs):
    cab, top = specs.get("cabinet_color"), specs.get("countertop_material")
    front = surf_mat(R, cab.surfaces.get(cab.field) if cab else None, cab.colours.get(cab.field) if cab else None,
                     R.M.paint(FRONT_HEX, 0.4)) if cab and not cab.neutral else R.M.paint(FRONT_HEX, 0.4)
    tile, _ms = _mid_info(TOP_ACG)
    tmat = R.M.acg(TOP_ACG, tile)
    if top and not top.neutral:
        tsf = top.surfaces.get(top.field)
        import os
        if os.environ.get("PS2_DRW_CTR") == "1":
            tsf = _drw_counter(top, tsf)
        tmat = surf_mat(R, tsf, top.colours.get(top.field), tmat)
        if os.environ.get("PS2_DRW_CTR") == "1":
            from .. import procfurn as PF
            box = {"top": tmat}
            PF.drw_metal(box)
            tmat = box["top"]
    return front, tmat


def _drw_counter(top, sf):
    from .. import materials as MT
    from ..build import spec_text
    if not isinstance(sf, dict) or (sf.get("cover") or "material") != "material":
        return sf
    try:
        hits = MT.surfaces_clip(spec_text(top), None, k=1)
    except Exception:
        return sf
    return dict(sf, acg=hits[0]["acg"]) if hits else sf


def _corner_walls(w: int) -> tuple:
    return ((w + 1) % 4, (w + 3) % 4)


def _layout(R, specs):
    s = specs.get("spatial_layout")
    p = s.place if (s is not None and s.place is not None and not s.neutral) else SPACE["place"]
    rank = (p.rank or {}).get("anchor") or {}
    main = PLc.anchor_wall(R, p.anchor)
    block = p.grouping == "middle" or main is None
    if main is None:
        main = 2
    pp = (s.proc.params if s is not None and s.proc is not None and not s.neutral else None) or {}
    if pp.get("runs") in ("1", "2", "3"):
        door = R.sh["door"][0]
        wp = {}
        for a, pr in rank.items():
            w = PLc.anchor_wall(R, a)
            if w is not None:
                wp[w] = max(wp.get(w, 0.0), pr)
        corner = sorted(_corner_walls(main), key=lambda w: (w == door, -wp.get(w, 0.0), w))
        n = int(pp["runs"])
        if n == 1:
            walls = [main]
        elif n == 2:
            walls = [main, (main + 2) % 4 if pp.get("turn") == "facing" else corner[0]]
        else:
            walls = [main] + corner
        if pp.get("block") in ("yes", "no"):
            block = pp["block"] == "yes"
        return walls, block, p
    walls = [main]
    pm = rank.get(p.anchor, 0.0)
    for a, pr in sorted(rank.items(), key=lambda kv: -kv[1]):
        w = PLc.anchor_wall(R, a)
        if w is not None and w not in walls and w != 0 and pr >= RUN_P and pr >= RUN_REL * pm:
            walls.append(w)
    return walls, block, p


def _run(R, wall, s0, s1, front, top, door, sink_s=None, hob_s=None, sill=None):
    L = s1 - s0
    mid = (s0 + s1) / 2
    fh = 0.32 if sill is None else max(0.12, min(0.32, sill - RUN_H - 0.04))
    p = B.cabinet_run(R.M, R.P, L, depth=RUN_D, h=RUN_H, door=door, front=front, top=top,
                      sink_at=None if sink_s is None else mid - sink_s, hob_at=None if hob_s is None else mid - hob_s,
                      faucet_h=fh)
    o = R.put(R.proc_wall(p, "counter_run", "kitchen_counter", wall, mid, 0.0, gap=0.01))
    if o is not None:
        PLc.add_top(R, o, "counter", z=RUN_H)
    return o


def _open_shelves(M, L, board, metal):
    p = core.Parts()
    p.mat("w", **board)
    p.mat("m", **metal)
    for z in (0.12, 0.54):
        p.box([0, 0, z + 0.02], [L, 0.28, 0.04], "w")
        for x in (-L / 2 + 0.12, L / 2 - 0.12):
            p.box([x, 0.1, z - 0.05], [0.03, 0.08, 0.1], "m")
    return p


def _uppers(R, wall, s0, s1, avoid, up, front, umat):
    cuts = sorted([(a - 0.05, b + 0.05) for (a, b, _sl) in windows_on(R, wall)] + avoid)
    segs, cur = [], s0
    for a, b in cuts:
        if a > cur:
            segs.append((cur, min(a, s1)))
        cur = max(cur, b)
    if cur < s1:
        segs.append((cur, s1))
    for a, b in segs:
        L = b - a
        if L < 0.45:
            continue
        if up["layout"] == "open":
            p = _open_shelves(R.M, L, umat or R.M.wood(), R.M.metal(R.P.metal))
        else:
            p = B.wall_cabinets(R.M, L, kind="glass" if up["fronts"] == "glass" else "closed", front=umat or front,
                                depth=UP_D, h=UP_H, seed=R.P.seed)
        o = R.put(R.proc_wall(p, "wall_storage", "wall_cabinet", wall, (a + b) / 2, UP_Z, gap=0.01,
                              placement="wall_mounted"))
        if o is not None and up["layout"] == "open":
            PLc.add_top(R, o, "shelf", inset=0.02, z=o["z"] + 0.16)


def _drw_krun_main(R, walls):
    if len(walls) != 1:
        return walls

    def span(w):
        s0, s1 = free_span(R, w, RUN_D, RUN_H + 0.05)
        return s1 - s0
    m = walls[0]
    sm = span(m)
    if sm >= 0.5 * R.wall_len(m):
        return walls
    door = R.sh["door"][0]
    cand = [w for w in (2, 3) if w not in (door, m)]
    best = max(cand, key=span, default=None)
    if best is not None and span(best) >= sm + 0.5:
        R.open_drw_krun = {"from": m, "to": best, "span_from": round(sm, 2), "span_to": round(span(best), 2)}
        return [best]
    return walls


def pre_hook(R, specs):
    if not hasattr(R.P, "metal"):
        R.P.metal = NEUTRAL_METAL
    front, top = _mats(R, specs)
    walls, block, place = _layout(R, specs)
    import os
    if os.environ.get("PS2_DRW_KRUN") == "1":
        walls = _drw_krun_main(R, walls)
    us = specs.get("upper_cabinets")
    up = dict(NEUTRAL_UP, **((us.proc.params if us is not None and us.proc else {}) or {}))
    umat = None
    if us is not None and not us.neutral and us.colours:
        umat = surf_mat(R, us.surfaces.get(us.field), us.colours.get(us.field), None)
    door = {"shaker": "shaker", "fluted": "shaker"}.get(up["fronts"], "flat")
    if up["layout"] == "drawers":
        door = "drawers"

    main = walls[0]
    L = R.wall_len(main)
    wins = windows_on(R, main)
    wc = sum((a + b) / 2 for a, b, _ in wins) / len(wins) if wins else L
    end_s = 0.45 if abs(0.45 - wc) >= abs(L - 0.45 - wc) else L - 0.45
    put_pool(R, "fridge", "fridge", main, end_s)
    runs, hob_done = [], False
    for i, w in enumerate(walls):
        s0, s1 = free_span(R, w, RUN_D, RUN_H + 0.05)
        s0, s1 = s0 + 0.02, s1 - 0.02
        if s1 - s0 < MIN_RUN:
            continue
        wn = [(a, b, sl) for (a, b, sl) in windows_on(R, w) if b > s0 + 0.3 and a < s1 - 0.3]
        sink = (max(s0 + 0.4, wn[0][0]) + min(s1 - 0.4, wn[0][1])) / 2 if (i == 0 and wn) else (s0 + (s1 - s0) / 3 if i == 0 else None)
        hob = None
        if not hob_done and s1 - s0 >= 1.8:
            far = s0 + 0.45 if sink is None or abs(sink - s0) > abs(sink - s1) else s1 - 0.45
            hob = max(s0 + 0.4, min(s1 - 0.4, far))
            hob_done = True
        o = _run(R, w, s0, s1, front, top, door, sink, hob, min(x[2] for x in wn) if wn else None)
        if o is not None:
            runs.append((w, s0, s1, hob))
    if block and runs:
        w, s0, s1, _h = runs[0]
        (px, py), (ux, uy), (nx, ny), Lw = core.wall_frame(R.sh, w)
        off = RUN_D + AISLE[place.spacing] + ISL_D / 2
        for ln in (2.0, 1.6, 1.2):
            done = False
            for f in sorted((0.2, 0.35, 0.5, 0.65, 0.8), key=lambda v: abs(v - place.along)):
                s = (1.0 - f) * Lw
                cx, cy = px + ux * s + nx * off, py + uy * s + ny * off
                p = B.cabinet_run(R.M, R.P, ln, depth=ISL_D, h=RUN_H, door=door, front=front, top=top,
                                  hob_at=None if hob_done else 0.0)
                o = R.proc(p, "counter_block", "kitchen_island", cx, cy, PLc._yaw(nx, ny))
                if R.put(o) is not None:
                    PLc.add_top(R, o, "counter", z=RUN_H)
                    hob_done, done = True, True
                    break
            if done:
                break
    splash = specs.get("backsplash_type")
    smat = surf_mat(R, splash.surfaces.get(splash.field), splash.colours.get(splash.field), top, True) \
        if splash is not None and not splash.neutral else top
    up_walls = [] if up["span"] == "none" else ([runs[0][0]] if up["span"] == "part" and runs else [r[0] for r in runs])
    for (w, s0, s1, hob) in runs:
        skin(R, w, smat, s0, s1, RUN_H, UP_Z, "backsplash")
        avoid = []
        if hob is not None:
            hp = B.range_hood(R.M, 0.6, "steel")
            R.put(R.proc_wall(hp, "hood", "range_hood", w, hob, 1.62, gap=0.01, placement="wall_mounted"))
            avoid = [(hob - 0.45, hob + 0.45)]
        if w in up_walls:
            _uppers(R, w, s0, s1, avoid, up, front, umat)


            R.open_proc_drawn = getattr(R, "open_proc_drawn", set()) | {"upper_cabinets"}


def hook(R, specs):
    R.open_built_in = SHR.built_in_bench(R, specs, "dining_seating")


PRE_HOOK = pre_hook
HOOK = hook
