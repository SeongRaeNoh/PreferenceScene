from __future__ import annotations

from . import _encoder, _features

TEMPLATE = "a 3D model of {}"
CLIP_SCALE = 100.0
THRESHOLD_FLOOR_WALL = 31.0
THRESHOLD_SMALL = 30.0
SIZE_WEIGHT = 10.0
SIZE_TOPN = 20


def pool_types() -> dict[str, int]:
    F = _features.get()
    return {t: int(len(r)) for t, r in F["type_rows"].items()}


def _rows(F, types):
    import numpy as np
    if types is None:
        return np.arange(len(F["uids"]), dtype=np.int64)
    bad = sorted(set(types) - set(F["type_rows"]))
    if bad:
        raise ValueError(f"unknown pool types {bad}; see pool_types()")
    return np.unique(np.concatenate([F["type_rows"][t] for t in dict.fromkeys(types)])) if types else \
        np.zeros(0, dtype=np.int64)


def objects(query: str, types: list[str] | None = None, size_cm: tuple[float, float, float] | None = None,
            k: int = 5, exclude: frozenset[str] = frozenset()) -> list[dict]:
    import numpy as np
    F = _features.get()
    rows = _rows(F, types)
    if k <= 0 or len(rows) == 0:
        return []
    text = TEMPLATE.format(str(query).strip())
    qc = _encoder.encode("clip", [text])[0]
    qs = _encoder.encode("sbert", [text])[0]
    clip = CLIP_SCALE * (F["clip_img"][rows] @ qc).max(axis=1)
    sbert = F["sbert"][rows] @ qs
    sem = clip + sbert
    plc = [F["placement"][i] for i in rows]
    thr = np.array([THRESHOLD_SMALL if p == "onObject" else THRESHOLD_FLOOR_WALL for p in plc])
    ok = clip > thr
    uids = [F["uids"][i] for i in rows]
    order = sorted(range(len(rows)), key=lambda j: (not ok[j], -round(float(sem[j]), 4), uids[j]))
    kept = [j for j in order if uids[j] not in exclude] or order[:1]
    head, tail = kept[:max(SIZE_TOPN, k)], kept[max(SIZE_TOPN, k):]
    diff = {}
    final = {j: float(sem[j]) for j in head}
    if size_cm is not None:
        tgt = np.sort(np.asarray(size_cm, dtype=np.float64))
        for j in head:
            dims = np.sort(F["size_m"][rows[j]].astype(np.float64) * 100.0)
            diff[j] = float(np.abs(dims - tgt).mean())
            final[j] = float(sem[j]) - SIZE_WEIGHT * diff[j] / 100.0
        head = sorted(head, key=lambda j: (not ok[j], -round(final[j], 4), uids[j]))
    out = []
    for j in (head + tail)[:k]:
        i = int(rows[j])
        w, d, h = (float(x) * 100.0 for x in F["size_m"][i])
        out.append({"uid": uids[j], "type": F["types"][i], "score": round(final.get(j, float(sem[j])), 4),
                    "bbox_cm": (round(w, 1), round(d, 1), round(h, 1)), "caption": F["captions"][i],
                    "placement": plc[j], "clip": round(float(clip[j]), 4), "sbert": round(float(sbert[j]), 4),
                    "size_diff_cm": round(diff[j], 2) if j in diff else None, "threshold_ok": bool(ok[j])})
    return out
