from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from PIL import Image

from facet.core.schema import CLICK_MIN_SHARE, TILE_VIEWS, RenderResult

from . import index_pass
from .index_pass import png_path_for, read_index

Panel = tuple[str, int, int, int, int]


def tile_keys(focus_eid: str) -> tuple[str, str, str]:
    return (TILE_VIEWS[0], TILE_VIEWS[1], f"focus:{focus_eid}")


def _focus_of(result: RenderResult, focus_eid: str | None) -> str:
    if focus_eid is not None:
        return focus_eid
    fs = [v.cam.focus_eid for v in result.views if v.cam.kind == "focus"]
    if len(fs) != 1:
        raise ValueError("pass focus_eid: the result has no or several focus views")
    return fs[0]


def panels(result: RenderResult, focus_eid: str | None = None, gap: int = 0) -> tuple[list[Panel], tuple[int, int]]:
    keys = tile_keys(_focus_of(result, focus_eid))
    vs = [result.view(k) for k in keys]
    H = max(v.height for v in vs)
    out: list[Panel] = []
    x = 0
    for k, v in zip(keys, vs):
        out.append((k, x, 0, v.width, v.height))
        x += v.width + gap
    return out, (x - gap, H)


def compose(result: RenderResult, focus_eid: str | None = None, gap: int = 0,
            bg: Sequence[int] = (255, 255, 255)) -> Image.Image:
    ps, (W, H) = panels(result, focus_eid, gap)
    tile = Image.new("RGB", (W, H), tuple(bg))
    for k, x, y, w, h in ps:
        with Image.open(result.view(k).rgb) as im:
            tile.paste(im.convert("RGB").resize((w, h)) if im.size != (w, h) else im.convert("RGB"), (x, y))
    return tile


def compose_index(result: RenderResult, focus_eid: str | None = None, gap: int = 0) -> np.ndarray:
    ps, (W, H) = panels(result, focus_eid, gap)
    out = np.zeros((H, W), dtype=np.uint16)
    for k, x, y, w, h in ps:
        v = result.view(k)
        idx = read_index(png_path_for(v.index)) if v.index else np.zeros((h, w), np.int64)
        out[y:y + idx.shape[0], x:x + idx.shape[1]] = idx.astype(np.uint16)
    return out


def write_tile(result: RenderResult, path: str, focus_eid: str | None = None) -> str:
    compose(result, focus_eid).save(path)
    return path


def panel_at(result: RenderResult, x: float, y: float, focus_eid: str | None = None, gap: int = 0
             ) -> tuple[str, int, int] | None:
    ps, _ = panels(result, focus_eid, gap)
    xi, yi = int(np.floor(x)), int(np.floor(y))
    for k, px, py, w, h in ps:
        if px <= xi < px + w and py <= yi < py + h:
            return k, xi - px, yi - py
    return None


def hit_test(result: RenderResult, x: float, y: float, focus_eid: str | None = None, gap: int = 0,
             min_share: float = CLICK_MIN_SHARE) -> tuple[str, str] | None:
    at = panel_at(result, x, y, focus_eid, gap)
    if at is None:
        return None
    key, lx, ly = at
    v = result.view(key)
    if not v.index:
        return None
    e = index_pass.hit_test(read_index(png_path_for(v.index)), lx, ly, v.shares, min_share)
    return None if e is None else (key, e)
