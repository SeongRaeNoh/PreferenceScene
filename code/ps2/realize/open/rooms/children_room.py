from __future__ import annotations

import math

from .. import place as PLc, spec as S
from . import bedroom as BR

SPACE = {"fixed": [("nightstand", 1)], "neutral_seats": [], "focal": "bed",
         "place": S.Place(anchor="wall_left", along=0.5, grouping="middle", k=1, symmetry=False, facing="focal",
                          spacing="normal")}
PROC_QUESTIONS = {"storage_solution": BR.PROC_QUESTIONS["storage_solution"]}
SEAT_TYPES = S.TYPE_GROUPS["seats"]


def activity_group(R, specs) -> dict:
    act = [s for s in specs.values() if s.cls == "activity" and not s.neutral and s.place is not None]
    tr = {"activity_moved": [], "activity_kept": []}
    if not act:
        return tr
    s = act[0]
    pl = s.place
    pcs = BR.floor_pieces(R, lambda o: BR._attr(R, o) == s.attr)
    if not pcs:
        return tr
    tables = [o for o in pcs if o.get("type") in BR.TABLE_TYPES]
    main = tables[0] if tables else max((o for o in pcs if o.get("type") not in SEAT_TYPES),
                                        key=lambda o: o["size"][0] * o["size"][1], default=pcs[0])
    wall = PLc.anchor_wall(R, pl.anchor)
    poses = (BR.centre_poses(R, pl.along) if wall is None
             else BR.wall_poses(R, wall, pl.along, main["size"][1]))
    m2 = BR.move(R, main, poses)
    if m2 is not None:
        main = m2
        tr["activity_moved"].append(main["id"])
    else:
        tr["activity_kept"].append(main["id"])
    fx, fy = BR._front(main)
    lx, ly = math.cos(main["yaw"]), math.sin(main["yaw"])
    seats = [o for o in pcs if o["id"] != main["id"] and o.get("type") in SEAT_TYPES]
    rest = [o for o in pcs if o["id"] != main["id"] and o.get("type") not in SEAT_TYPES]
    fg, sg = BR.FRONT_GAP[pl.spacing], BR.SIDE_GAP[pl.spacing]
    for i, o in enumerate(seats):
        dist = main["size"][1] / 2 + fg + o["size"][1] / 2
        offs = [0.0, -0.6, 0.6, -1.0, 1.0] if i == 0 else [0.6 * (1 if i % 2 else -1), -0.6, 0.6, 0.0]
        yaw = math.atan2(-fx, fy)
        cands = [(main["x"] + fx * dist + lx * dx, main["y"] + fy * dist + ly * dx, yaw) for dx in offs]
        o2 = BR.move(R, o, cands)
        (tr["activity_moved"] if o2 is not None else tr["activity_kept"]).append(o["id"])
    side = 1.0
    for o in rest:
        cands = []
        for sd in (side, -side):
            off = sd * (main["size"][0] / 2 + sg + o["size"][0] / 2)
            back = -(main["size"][1] / 2 - o["size"][1] / 2)
            cands.append((main["x"] + lx * off + fx * back, main["y"] + ly * off + fy * back, main["yaw"]))
        o2 = BR.move(R, o, cands)
        (tr["activity_moved"] if o2 is not None else tr["activity_kept"]).append(o["id"])
        side = -side
    return tr


def finish_tint(R, specs) -> int:
    fin = [s for s in specs.values() if s.cls == "finish" and s.field == "furniture" and not s.neutral]
    if not fin or not fin[0].colours.get("furniture"):
        return 0
    from .. import build as OB
    from ... import core
    hx, n = fin[0].colours["furniture"], 0
    for o in R.objs:
        if o.get("layer") is not None or not S.is_furniture(o.get("type") or ""):
            continue
        a = OB.asset(o.get("asset", ""))
        if a is None:
            continue
        t = core.fit_tint(a.get("mean_srgb") or [0.5, 0.5, 0.5], core.hex2rgb(hx), OB.SURF_B)
        if t != [0.0, 1.0, 1.0]:
            o["hsv_tint"] = t
            n += 1
    return n


def PRE(R, specs):
    BR.builtin_run(R, specs, SPACE["place"])


def POST(R, specs):
    tr = {"replaced_cases": BR.remove_replaced_cases(R, specs)}
    tr.update(BR.bed_group(R, specs, "children_room", None, SPACE["place"]))
    tr.update(activity_group(R, specs))
    tr["finish_tinted"] = finish_tint(R, specs)
    R.open_room_trace = tr


PRE_HOOK = PRE
HOOK = POST
