from __future__ import annotations

from ..window._dfinish import finish as _finish

CAT = "panelling"
BEVEL = 0.001


def finish(mesh_data, params=None):
    return _finish(mesh_data, CAT, BEVEL)
