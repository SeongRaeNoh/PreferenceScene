from __future__ import annotations

BASE_KIND = {"blinds": "venetian", "roman": "roman", "shutters": "shutters", "roller_blind": "roller",
             "frosted": "frosted", "stained_glass": "stained"}


def curtain_patterns(plan, values) -> tuple:
    return ("stripe",) if (plan or {}).get("window_treatment") == "Patterned Curtains" else values
