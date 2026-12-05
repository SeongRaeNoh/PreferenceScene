from __future__ import annotations

from .. import spec as S

SPACE = {"fixed": [("coffee_table", 1), ("side_table", 1)], "neutral_seats": [("sofa", 1), ("armchair", 2)],
         "focal": "coffee_table", "place": S.Place(anchor="center", along=0.5, grouping="middle", k=1,
                                                  symmetry=True, facing="focal", spacing="normal")}
HOOK = None
PROC_QUESTIONS: dict = {}
