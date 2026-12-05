from __future__ import annotations

from ... import core
from .. import spec as S


SHELL = dict(W=5.4, D=4.4, H=2.8, door=(0, 4.3, 0.9), windows=[(2, 1.1, 1.1, 0.8, 1.5), (2, 2.7, 1.1, 0.8, 1.5)])
core.SHELLS.setdefault("office", SHELL)
core.RENDER_ROOM_TYPE.setdefault("office", "office")

SPACE = {"fixed": [("desk", 1), ("office_chair", 1)], "neutral_seats": [], "focal": None,
         "place": S.Place(anchor="wall_left", along=0.5, grouping="middle", k=1, symmetry=False,
                          facing="each_other", spacing="normal")}

PROC_QUESTIONS = {
    "desk_type": {"category": "tables", "questions": {
        "work_height": ("At what height do people work at it?",
                        {"seated": "seated, at a usual table height", "standing": "standing, at a raised top"},
                        "ours; drawn as a target height (WORK_H) on the catalogue size column size_h_m")}},
}


from ..groups import (CHAIR_GAP, PASSAGE, SEAT_T, STEP, STORE_T, WALL_GAP, WORK_H, WORK_T, by_height,
                      detach, front, owned, posed, put_all, run_on_wall, seat_poses, spec_uids, storage_runs,
                      swap_asset, wall_order, wall_positions, work_groups, yaw_of)


def HOOK(R, specs) -> None:
    tr = {"work": work_groups(R, specs, "desk_type"), "storage": storage_runs(R, specs, "storage_solution")}
    R.room_hook = tr


PRE_HOOK = None
