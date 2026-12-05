from __future__ import annotations

import base64
import io
import json
import os
import threading
from functools import lru_cache

from .. import core

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
REPO_DATA = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "data"))
MAX_PX = 640
QUALITY = 85
ROUGH = 0.85
_LOCK = threading.Lock()
_FAKE = None


def covers_dir() -> str:
    return os.environ.get("PS2_IMAGE_COVERS") or os.path.join(os.environ.get("PREFSCENE_ROOT") or REPO_DATA, "assets",
                                                              "image_covers")


@lru_cache(maxsize=1)
def table() -> dict:
    import numpy as np
    z = np.load(os.path.join(DATA, "image_covers.npz"))
    meta = json.load(open(os.path.join(DATA, "image_covers.json")))
    bad = set(meta["excluded"])
    keep = [i for i, u in enumerate(z["uids"]) if bool(z["in_pool"][i]) and str(u) not in bad]
    d = covers_dir()
    missing = [str(z["uids"][i]) for i in keep if not os.path.exists(os.path.join(d, f"{z['uids'][i]}.jpg"))]
    if missing:
        raise FileNotFoundError(
            f"{len(missing)} of {len(keep)} image covers are missing in {d} (first: {missing[0]}.jpg); build them with "
            f"'python scripts/build_covers.py' (README.md, Assets), or set PS2_IMAGE_COVERS to their folder")
    return {"uids": [str(z["uids"][i]) for i in keep], "clip": z["clip"][keep].astype(np.float32)}


def retrieve(text: str, k: int = 5, exclude: frozenset = frozenset()) -> list[dict]:
    if _FAKE is not None:
        return [{"uid": u, "clip": 0.0} for u in _FAKE(text)][:k]
    from . import _encoder
    T = table()
    q = _encoder.encode("clip", [str(text).strip()])[0]
    sim = T["clip"] @ q
    order = sorted(range(len(T["uids"])), key=lambda i: (-round(float(sim[i]) * 100.0, 4), T["uids"][i]))
    kept = [i for i in order if T["uids"][i] not in exclude] or order[:1]
    return [{"uid": T["uids"][i], "clip": round(float(sim[i]) * 100.0, 4)} for i in kept[:k]]


def _image(uid: str):
    from PIL import Image
    return Image.open(os.path.join(covers_dir(), f"{uid}.jpg")).convert("RGB")


def crop_box(iw: int, ih: int, aspect: float) -> tuple:
    if iw / ih > aspect:
        cw = ih * aspect
        x0 = (iw - cw) / 2
        return (x0, 0.0, x0 + cw, float(ih))
    ch = iw / aspect
    y0 = (ih - ch) / 2
    return (0.0, y0, float(iw), y0 + ch)


def jpg_b64(uid: str, aspect: float, part: tuple = (0.0, 0.0, 1.0, 1.0)) -> str:
    im = _image(uid)
    x0, y0, x1, y1 = crop_box(im.width, im.height, aspect)
    u0, v0, u1, v1 = part
    box = (x0 + (x1 - x0) * u0, y0 + (y1 - y0) * v0, x0 + (x1 - x0) * u1, y0 + (y1 - y0) * v1)
    im = im.crop(tuple(int(round(b)) for b in box))
    s = MAX_PX / max(im.width, im.height)
    if s < 1.0:
        im = im.resize((max(1, int(round(im.width * s))), max(1, int(round(im.height * s)))))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=QUALITY)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def image_mat(b64: str, w: float, h: float) -> dict:
    return {"pat": {"kind": "image", "jpg": b64, "tile": [round(w, 4), round(h, 4)]}, "tile": [round(w, 4), round(h, 4)],
            "rough": ROUGH}


def panel(mat: dict, w: float, h: float, t: float = 0.012):
    p = core.Parts()
    p.mat("s", **mat)
    p.box([w / 2, 0, h / 2], [w, t, h], "s")
    return p


def wall_pieces(R, wall, s0, s1, z0, z1) -> list:
    wins = sorted((o, o + wd, sl, sl + h) for (w, o, wd, sl, h) in R.sh["windows"] if w == wall)
    pieces, cur = [], s0
    for (a, b, sl, hd) in wins:
        if b <= s0 or a >= s1:
            continue
        if a > cur:
            pieces.append((cur, a, z0, z1))
        if sl > z0:
            pieces.append((max(a, s0), min(b, s1), z0, min(sl, z1)))
        if hd < z1:
            pieces.append((max(a, s0), min(b, s1), max(hd, z0), z1))
        cur = b
    if cur < s1:
        pieces.append((cur, s1, z0, z1))
    return [p for p in pieces if p[1] - p[0] >= 0.02 and p[3] - p[2] >= 0.02]


def draw_wall(R, wall: int, text: str, base: str, s0: float = 0.0, s1: float | None = None, z0: float = 0.0,
              z1: float | None = None, t: float = 0.012, exclude: frozenset = frozenset()) -> dict | None:
    s1 = R.wall_len(wall) if s1 is None else s1
    z1 = R.H - 0.005 if z1 is None else z1
    hits = retrieve(text, k=1, exclude=exclude)
    if not hits:
        return None
    uid = hits[0]["uid"]
    W, H = s1 - s0, z1 - z0

    (_p, (ux, uy), (nx, ny), _L) = core.wall_frame(R.sh, wall)
    right = (ux * (-ny) + uy * nx) > 0
    for (a, b, za, zb) in wall_pieces(R, wall, s0, s1, z0, z1):
        u0, u1 = ((a - s0) / W, (b - s0) / W) if right else ((s1 - b) / W, (s1 - a) / W)
        v0, v1 = (z1 - zb) / H, (z1 - za) / H
        w, h = b - a - 0.004, zb - za - 0.002
        mat = image_mat(jpg_b64(uid, W / H, (u0, v0, u1, v1)), w, h)
        o = R.proc_wall(panel(mat, w, h, t), base, "wall_panel", wall, (a + b) / 2, z=za, gap=0.001,
                        placement="wall_mounted", layer="skin")
        R.put(o)
    return {"uid": uid, "clip": hits[0]["clip"], "wall": wall}
