from __future__ import annotations

from ..storage import finish_bl as _storage_finish


def finish(mesh_data, params, cat="fixtures", name=None, bevel=True):
    return _storage_finish.finish(mesh_data, params, cat=cat, name=name, bevel=bevel)
