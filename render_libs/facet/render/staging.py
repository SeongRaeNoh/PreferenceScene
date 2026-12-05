from __future__ import annotations

import contextlib
import errno
import glob
import json
import os
import shutil
import tempfile
import threading
from collections.abc import Iterator


def make_stage(base: str | None = None) -> str:
    if base:
        os.makedirs(base, exist_ok=True)
    return tempfile.mkdtemp(prefix=f"facet_stage_{os.getpid()}_", dir=base or None)


def clear(stage: str) -> None:
    for f in os.listdir(stage):
        p = os.path.join(stage, f)
        if os.path.isfile(p) or os.path.islink(p):
            os.remove(p)


def take(stage: str, pattern: str) -> str:
    found = sorted(glob.glob(os.path.join(stage, pattern)))
    if len(found) != 1:
        raise RuntimeError(f"expected one {pattern!r} in {stage}, found {[os.path.basename(f) for f in found]}")
    return found[0]


def _tmp_name(dst: str) -> str:
    root, ext = os.path.splitext(dst)
    return f"{root}.part{os.getpid()}_{threading.get_ident()}{ext}"


def place(src: str, dst: str) -> str:
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    try:
        os.replace(src, dst)
        return dst
    except OSError as e:
        if e.errno != errno.EXDEV:
            raise
    tmp = _tmp_name(dst)
    try:
        shutil.copyfile(src, tmp)
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    os.remove(src)
    return dst


@contextlib.contextmanager
def atomic_path(dst: str) -> Iterator[str]:
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
    tmp = _tmp_name(dst)
    try:
        yield tmp
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def write_json(path: str, obj, **kw) -> str:
    with atomic_path(path) as tmp, open(tmp, "w") as fh:
        json.dump(obj, fh, **kw)
    return path
