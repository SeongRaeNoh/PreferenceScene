from __future__ import annotations

import hashlib
import os
import threading

DEFAULT_PATH = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..",
                                             "data", "open_retrieval", "open_features_v1.npz"))
FEATURES_MD5 = "05dbf91a4f878405de146a66ed618b2f"

_LOCK = threading.Lock()
_DATA: dict | None = None


def _md5(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def _prepare(z: dict) -> dict:
    import numpy as np
    d = {k: z[k] for k in z}
    for k in ("clip_img", "sbert", "acg_clip", "colour_clip"):
        d[k] = np.ascontiguousarray(d[k], dtype=np.float32)
    d["uids"] = [str(u) for u in d["uids"]]
    d["types"] = [str(t) for t in d["types"]]
    d["placement"] = [str(p) for p in d["placement"]]
    d["captions"] = [str(c) for c in d["captions"]]
    d["acg_ids"] = [str(a) for a in d["acg_ids"]]
    d["colour_names"] = [str(n) for n in d["colour_names"]]
    d["colour_hex"] = [str(h) for h in d["colour_hex"]]
    d["size_m"] = np.asarray(d["size_m"], dtype=np.float32)
    rows: dict[str, list[int]] = {}
    for i, t in enumerate(d["types"]):
        rows.setdefault(t, []).append(i)
    d["type_rows"] = {t: np.array(r, dtype=np.int64) for t, r in sorted(rows.items())}
    d["row_of_uid"] = {u: i for i, u in enumerate(d["uids"])}
    d["acg_row"] = {a: i for i, a in enumerate(d["acg_ids"])}
    return d


def get() -> dict:
    global _DATA
    if _DATA is not None:
        return _DATA
    with _LOCK:
        if _DATA is None:
            import numpy as np
            env = os.environ.get("PS2_OPEN_FEATURES")
            path = env or DEFAULT_PATH
            if not env:
                m = _md5(path)
                if m != FEATURES_MD5:
                    raise RuntimeError(f"open retrieval features {path}: md5 {m} != {FEATURES_MD5}")
            with np.load(path, allow_pickle=False) as z:
                _DATA = _prepare({k: z[k] for k in z.files})
    return _DATA


def set_for_test(arrays: dict | None) -> None:
    global _DATA
    with _LOCK:
        _DATA = None if arrays is None else _prepare(arrays)
