from __future__ import annotations

from ._dfinish import finish as _finish

CAT = "window"
BEVEL = 0.0008


def finish(mesh_data, params=None):
    return _finish(mesh_data, CAT, BEVEL)
