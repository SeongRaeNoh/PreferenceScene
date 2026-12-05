from __future__ import annotations

from ..seating.finish_bl import finish as _finish

CAT = "beds"


def finish(mesh_data, params=None):
    return _finish(mesh_data, params, cat=CAT)
