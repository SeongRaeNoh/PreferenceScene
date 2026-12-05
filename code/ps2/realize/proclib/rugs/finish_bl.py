from __future__ import annotations

from ..window._dfinish import finish as _finish

CAT = "rugs"
BEVEL = None


def finish(mesh_data, params=None):
    return _finish(mesh_data, CAT, BEVEL)
