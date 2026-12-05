from __future__ import annotations

UPPER_PIECE = {"Closed Wall Cabinets": "upper_closed", "Glass-Front Cabinets": "upper_glass",
               "Open Shelves": "upper_open", "No Upper Storage": "upper_closed"}
VANITY_PIECE = {"Floating Double Vanity": "vanity_floating", "Washstand on Legs": "vanity_washstand",
                "Wall-Hung Console": "vanity_console", "Built-In Vanity Cabinet": "vanity_builtin",
                "Pedestal Sink": "vanity_pedestal"}
SHOWER_PIECE = {"Frameless Glass Walk-in": "shower_walkin", "Black-Framed Glass Enclosure": "shower_framed",
                "Bathtub with Curtain": "bathtub", "Open Shower with Bench": "shower_bench"}


def plan_piece(room, plan, typ):
    plan = plan or {}
    if typ == "wall_cabinet" and room == "kitchen":
        return UPPER_PIECE.get(plan.get("upper_cabinets"))
    if typ == "vanity":
        return VANITY_PIECE.get(plan.get("vanity_layout"))
    if typ == "shower":
        p = SHOWER_PIECE.get(plan.get("shower_configuration"))
        return p if p != "bathtub" else None
    return None


def thick_counter(plan) -> bool:
    return (plan or {}).get("countertop_material") == "Butcher Block Wood"
