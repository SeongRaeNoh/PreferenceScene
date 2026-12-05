from __future__ import annotations

from ... import core
from .. import spec as S
from . import _shared as SHR

ROOM = "dining_room"
SHELL = dict(W=5.6, D=4.8, H=2.8, door=(0, 4.5, 0.9), windows=[(3, 0.8, 1.3, 0.8, 1.5), (3, 2.5, 1.3, 0.8, 1.5)])
core.SHELLS.setdefault(ROOM, SHELL)
core.RENDER_ROOM_TYPE.setdefault(ROOM, "dining")

SPACE = {"fixed": [("dining_table", 1)], "neutral_seats": [("chair", 4)], "focal": "dining_table",
         "place": S.Place(anchor="center", along=0.5, grouping="middle", k=1, symmetry=True, facing="focal",
                          spacing="normal")}
PROC_QUESTIONS = {
    "table_setting": {"category": "tables", "questions": dict(SHR.PROC_SETS["table_cover"])},
    "seating_arrangement": {"category": "seating", "questions": dict(SHR.PROC_SETS["built_in_seat"])},
}


def hook(R, specs):
    R.open_built_in = SHR.built_in_bench(R, specs, "seating_arrangement")
    R.open_cover = SHR.table_cover(R, specs, "table_setting")


HOOK = hook
PRE_HOOK = None
