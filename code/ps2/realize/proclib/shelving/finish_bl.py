from __future__ import annotations

from ..storage.finish_bl import finish as _finish


def finish(mesh_data, params, name=None, bevel=True):
    return _finish(mesh_data, params, cat="shelving", name=name, bevel=bevel)
