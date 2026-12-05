from __future__ import annotations

from . import spec as _S

GALLERY_CONTENT = {"Abstract Paintings": "abstract", "Black-and-White Photographs": "photo"}
MIRROR_KIND = {"Oversized Full Wall": "full", "Antique Ornate Frame": "ornate", "Tri-Fold Medicine Cabinet": "trifold",
               "Asymmetrical Cluster": "cluster"}
MIRROR_FRAME_DEFAULT = {"full": "thin_metal", "ornate": "ornate", "trifold": "none", "cluster": "thin_metal"}


def owned_content(room, plan, slot):
    plan = plan or {}
    if room == "gallery":
        at = plan.get("art_type")
        if at in GALLERY_CONTENT:
            return GALLERY_CONTENT[at]
        if at == "Classical Paintings":
            return "portrait" if "sk" in _S._kit_mats(slot) else "landscape"
        if at == "Textile Hangings":
            return "geometric"
    if room == "library" and plan.get("decor_theme") == "Abstract Paintings":
        return "abstract"
    return None


def owned_frames(room, plan):
    if room == "gallery":
        at = (plan or {}).get("art_type")
        if at == "Classical Paintings":
            return ("thin_wood", "gilded")
        if at == "Black-and-White Photographs":
            return ("thin_black", "white_mat", "black_mat")
    return None


def plan_cabinet(plan) -> bool:
    return (plan or {}).get("mirror_type") == "Tri-Fold Medicine Cabinet"


def mirror_kind(plan):
    return MIRROR_KIND.get((plan or {}).get("mirror_type"))


def mirror_frame_default(kind) -> str:
    return MIRROR_FRAME_DEFAULT.get(kind, "thin_metal")


def mirror_frames(kind) -> tuple:
    if kind == "ornate":
        return ("ornate",)
    return ("none", "thin_metal", "wood")
