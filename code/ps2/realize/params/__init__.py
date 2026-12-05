from __future__ import annotations

import importlib

_SPECS: dict = {}


def specs(room: str) -> dict:
    if room not in _SPECS:
        name = f"{__name__}.{room}"
        try:
            mod = importlib.import_module(name)
        except ModuleNotFoundError as e:
            if e.name != name:
                raise
            mod = None
        if mod is not None and getattr(mod, "ROOM", room) != room:
            raise ValueError(f"{name}.ROOM = {mod.ROOM!r}, expected {room!r}")
        _SPECS[room] = dict(getattr(mod, "SPECS", {}) or {})
    return _SPECS[room]


def get(room: str, attr: str):
    return specs(room).get(attr)
