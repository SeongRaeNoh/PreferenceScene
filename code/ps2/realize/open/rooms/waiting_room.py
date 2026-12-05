from __future__ import annotations

from ... import build as B, core
from .. import spec as S

SPACE = {"fixed": [("reception_desk", 1), ("coffee_table", 1)], "neutral_seats": [("chair", 6)],
         "focal": "coffee_table", "place": S.Place(anchor="wall_back", along=0.5, grouping="edge", k=1,
                                                  symmetry=True, facing="focal", spacing="normal")}

PANEL_FAMILIES = ("Fabric", "Leather", "Carpet", "Cork", "Wicker")
WALL = 2
MARGIN = 0.3
RELIEF_Z = (1.05, 2.45)


def _attr_of(R, o, attr):
    if o is not None:
        if not hasattr(R, "open_attr"):
            R.open_attr = {}
        R.open_attr[o["id"]] = attr


def _mat(R, surf: dict, hexcol: str | None) -> dict | None:
    mid = surf.get("acg")
    if mid:
        ms = core.catalog()["mat_by_id"].get(mid, {})
        tile = round(ms["physical_size_cm"][0] / 100.0, 3) if ms.get("physical_size_cm") else 1.0
        return R.M.acg(mid, tile, tint=R.P.surf_tint(ms.get("mean_srgb"), surf.get("tint")))
    if hexcol:
        return {"rgb": B.rgb(hexcol), "rough": 0.85}
    return None


def _family(surf: dict) -> str:
    return core.catalog()["mat_by_id"].get(surf.get("acg") or "", {}).get("family") or ""


def _skin(R, attr, mat, s0, s1, z0, z1, base):
    p = B.skin(mat, s1 - s0 - 0.004, z1 - z0 - 0.002, 0.012)
    o = R.proc_wall(p, base, "wall_panel", WALL, (s0 + s1) / 2, z=z0, gap=0.001, placement="wall_mounted",
                    layer="skin")
    _attr_of(R, R.put(o), attr)


def _relief(R, attr, mat, s0, s1, panels: bool):
    z0, z1 = RELIEF_Z
    h = z1 - z0
    n = max(1, int(round((s1 - s0) / 1.0)))
    sec = (s1 - s0) / n
    for i in range(n):
        a = s0 + i * sec
        p = core.Parts()
        p.mat("m", **mat)
        p.mat("back", rgb=[0.05, 0.05, 0.05], rough=0.9)
        w = sec - 0.02
        if panels:
            k = max(1, int(w // 0.6))
            pw = (w - 0.05 * (k - 1)) / k
            for j in range(k):
                p.rbox([-w / 2 + pw / 2 + j * (pw + 0.05), 0.0, h / 2], [pw, 0.04, h], "m", r=0.012)
        else:
            p.box([0.0, 0.012, h / 2], [w, 0.008, h], "back")
            for j in range(int(w / 0.085)):
                p.box([-w / 2 + 0.085 * (j + 0.5), -0.008, h / 2], [0.045, 0.04, h], "m")
        o = R.proc_wall(p, "acoustic", "wall_panel", WALL, a + sec / 2, z=z0, gap=0.002, placement="wall_mounted",
                        layer="skin")
        _attr_of(R, R.put(o), attr)


def hook(R, specs) -> None:
    L = R.wall_len(WALL)
    acou = next((s for s in specs.values() if s.cls == "wall_finish" and s.field == "acoustic"), None)
    jobs = []
    if acou is not None and not acou.neutral:
        f = acou.surfaces.get("acoustic") or {}
        hx = acou.colours.get("acoustic")
        cover = f.get("cover")
        if cover == "pattern" and f.get("pattern"):
            base = hx or R.P.wall_hex
            cols = [B.rgb(base), B.rgb(B.hexmix(base, "#ffffff", 0.45)), B.rgb(B.hexmix(base, "#000000", 0.3))]
            jobs.append(("acoustic", acou.attr, {"pat": {"kind": f["pattern"], "cols": cols, "tile": [0.6, 0.6],
                                                         "n": 4}, "rough": 0.8}, "skin"))
        elif cover in ("material", "relief", "panels", "image"):
            m = _mat(R, f, hx)
            if m is not None:
                jobs.append(("acoustic", acou.attr, m, "panels" if cover == "panels" or _family(f) in PANEL_FAMILIES
                             else "slats") if cover in ("relief", "panels") else ("acoustic", acou.attr, m, "skin"))

    if not jobs:
        return
    spans = {"acoustic": (MARGIN, L - MARGIN)}
    for kind, attr, m, form in jobs:
        s0, s1 = spans[kind]
        if form == "skin":
            _skin(R, attr, m, s0, s1, 0.0, R.H - 0.005, "acoustic")
        else:
            _relief(R, attr, m, s0, s1, form == "panels")


HOOK = hook
PRE_HOOK = None
PROC_QUESTIONS: dict = {}
