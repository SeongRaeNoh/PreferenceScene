from __future__ import annotations

import os
from collections.abc import Iterable, Mapping

import numpy as np

from facet.core.schema import CLICK_MIN_SHARE, eid_from_pass_index

from . import imgio


def png_path_for(index_path: str) -> str:
    return index_path[:-4] + ".png" if index_path.endswith(".exr") else index_path


def read_index(path: str) -> np.ndarray:
    if path.endswith(".exr"):
        return np.rint(imgio.read_single(path).astype(np.float64)).astype(np.int64)
    return imgio.read_png16(path).astype(np.int64)


def counts_to_shares(counts: Mapping[int, int], total: int, eids: Iterable[str] | None = None
                     ) -> tuple[dict[str, float], float, dict[int, int]]:
    allowed = set(eids) if eids is not None else None
    shares: dict[str, float] = {}
    unknown: dict[int, int] = {}
    bg = 0
    for idx, n in counts.items():
        idx = int(idx)
        if idx == 0:
            bg += n
            continue
        e = eid_from_pass_index(idx)
        if e is None or (allowed is not None and e not in allowed):
            unknown[idx] = n
            continue
        shares[e] = shares.get(e, 0.0) + n / total
    return shares, bg / total, unknown


def shares_from_index(idx: np.ndarray, eids: Iterable[str] | None = None) -> dict[str, float]:
    vals, cnt = np.unique(idx, return_counts=True)
    return counts_to_shares(dict(zip(vals.tolist(), cnt.tolist())), idx.size, eids)[0]


def hit_test(idx: np.ndarray, x: float, y: float, shares: Mapping[str, float],
             min_share: float = CLICK_MIN_SHARE) -> str | None:
    h, w = idx.shape
    xi, yi = int(np.clip(x, 0, w - 1)), int(np.clip(y, 0, h - 1))
    e = eid_from_pass_index(int(idx[yi, xi]))
    if e is None:
        return None
    return e if shares.get(e, 0.0) >= min_share else None


def mark_positions(idx: np.ndarray, min_share: float = CLICK_MIN_SHARE) -> dict[str, tuple[int, int]]:
    out: dict[str, tuple[int, int]] = {}
    n = idx.size
    for v in np.unique(idx):
        e = eid_from_pass_index(int(v))
        if e is None:
            continue
        ys, xs = np.nonzero(idx == v)
        if len(ys) / n < min_share:
            continue
        cy, cx = int(np.median(ys)), int(np.median(xs))
        if idx[cy, cx] != v:
            k = int(np.argmin((ys - cy) ** 2 + (xs - cx) ** 2))
            cy, cx = int(ys[k]), int(xs[k])
        out[e] = (cx, cy)
    return out


def exists(path: str | None) -> bool:
    return bool(path) and os.path.exists(path)
