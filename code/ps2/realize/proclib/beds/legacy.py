from __future__ import annotations

CHILD_FORM = {"Single Bed": "single", "Bunk Bed": "bunk", "House-Frame Bed": "house", "Canopy Bed": "canopy",
              "Low Floor Bed": "low_floor"}
FRAME_HEAD = {"Solid Wood": ("none", "low_panel", "slatted"), "Upholstered Fabric": ("tall_padded", "channel"),
              "Metal Frame": ("none", "metal_bars")}


def form_of(room, plan) -> str:
    if room == "children_room":
        return CHILD_FORM.get(plan.get("bed_type"), "single")
    return "standard"


def constrain(room, plan, slot=None) -> dict:
    out = {}
    form = form_of(room, plan)
    out["form"] = (form,)
    if room == "bedroom":
        fm = plan.get("bed_frame_material")
        if fm in FRAME_HEAD:
            out["headboard"] = FRAME_HEAD[fm]
        if plan.get("furniture_layout") == "Raised Platform":
            out["footboard"] = ("none",)
            out["under"] = ("platform",)
        if plan.get("storage_solution") == "Under-Bed Drawers":
            out["under"] = ("drawers",)
    elif room == "children_room":
        if form in ("single", "low_floor"):
            out["headboard"] = ("none", "low_panel", "slatted")
        if form == "low_floor":
            out["footboard"] = ("none",)
            out["under"] = ("platform",)
        if form in ("bunk", "canopy", "house"):
            out["headboard"] = ("low_panel",)
            out["footboard"] = ("none",) if form == "house" else ("low",)
            out["under"] = ("legs",) if form == "canopy" else ("platform",)
    else:
        out["headboard"] = ("none", "low_panel", "slatted", "tall_padded", "channel", "metal_bars")
    return out


def default_for(slot) -> dict:
    d = {"form": form_of(slot.room, slot.plan)}
    if slot.room == "bedroom":
        fm = slot.plan.get("bed_frame_material")
        d.update({"Solid Wood": {"headboard": "low_panel", "under": "platform"},
                  "Upholstered Fabric": {"headboard": "channel", "under": "legs"},
                  "Metal Frame": {"headboard": "metal_bars", "under": "legs", "footboard": "low"}}.get(fm, {}))
    else:
        d.update({"headboard": "low_panel", "footboard": "low", "bedding_style": "tucked"})
    return d


def _room_plan(P):
    return getattr(P, "room", None), (getattr(P, "v", {}) or {})


def kit_headboard(P, km) -> bool:
    room, plan = _room_plan(P)
    return room == "bedroom" and plan.get("bed_frame_material") == "Upholstered Fabric" and "fr" in km


def frame_leg(P, km, wood, metal, head_fab):
    room, plan = _room_plan(P)
    frame, leg = wood, wood
    if room == "bedroom":
        fm = plan.get("bed_frame_material")
        if fm == "Upholstered Fabric":
            frame = head_fab
        elif fm == "Metal Frame":
            frame, leg = metal, metal
    elif room == "children_room":
        fin = plan.get("furniture_finish")
        if fin in ("White Painted", "Bright Primary Colours", "Rattan & Cane") and "fr" in km:
            frame = leg = dict(km["fr"])
    return frame, leg
