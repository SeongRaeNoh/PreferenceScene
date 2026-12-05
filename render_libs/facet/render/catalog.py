from __future__ import annotations

import glob
import json
import os
import threading
from dataclasses import dataclass

DEFAULT_ROOT = os.environ.get("PREFSCENE_ROOT", os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "data")))


class CatalogError(KeyError):
    pass


@dataclass(frozen=True)
class AssetRecord:

    uid: str
    glb: str
    rot_z: float
    scale: float
    offset: tuple[float, float, float]
    dims: tuple[float, float, float]
    type: str = ""

    def to_dict(self) -> dict:
        return {"uid": self.uid, "glb": self.glb, "rot_z": self.rot_z, "scale": self.scale,
                "offset": list(self.offset), "dims": list(self.dims), "type": self.type}


@dataclass(frozen=True)
class MaterialRecord:

    id: str
    maps: dict
    size_m: tuple[float, float]
    family: str = ""
    mean_srgb: tuple[float, float, float] = (0.5, 0.5, 0.5)

    def to_dict(self) -> dict:
        return {"id": self.id, "maps": dict(self.maps), "size_m": list(self.size_m), "family": self.family,
                "mean_srgb": list(self.mean_srgb)}


class AssetCatalog:
    def __init__(self, root: str | None = None) -> None:
        base = (root or DEFAULT_ROOT).rstrip("/")
        self.root = base if os.path.basename(base) == "assets" else os.path.join(base, "assets")
        self._assets: dict[str, AssetRecord] | None = None
        self._materials: dict[str, MaterialRecord] | None = None
        self._hdris: dict[str, str] | None = None
        self.asset_source = ""


        self._load_lock = threading.RLock()


    def _load_assets(self) -> dict[str, AssetRecord]:
        if self._assets is not None:
            return self._assets
        with self._load_lock:
            if self._assets is None:
                self._assets = self._read_assets()
        return self._assets

    def _read_assets(self) -> dict[str, AssetRecord]:
        out: dict[str, AssetRecord] = {}
        table = os.path.join(self.root, "asset_table.jsonl")
        if os.path.exists(table):
            with open(table) as fh:
                for line in fh:
                    r = json.loads(line)
                    out[r["uid"]] = AssetRecord(
                        r["uid"], os.path.join(self.root, r["glb_path"]), float(r["canon_rot_z"]),
                        float(r["canon_scale"]), tuple(float(x) for x in r["canon_offset"]),
                        (float(r["size_w_m"]), float(r["size_d_m"]), float(r["size_h_m"])), r.get("type", ""))
            self.asset_source = table
        else:
            out = self._load_dev_assets()

        proc = os.path.join(self.root, "procedural", "procedural_table.jsonl")
        if os.path.exists(proc):
            with open(proc) as fh:
                for line in fh:
                    if line.strip():
                        r = json.loads(line)
                        out[r["uid"]] = AssetRecord(
                            r["uid"], os.path.join(self.root, r["glb_path"]), float(r["canon_rot_z"]),
                            float(r["canon_scale"]), tuple(float(x) for x in r["canon_offset"]),
                            (float(r["size_w_m"]), float(r["size_d_m"]), float(r["size_h_m"])), r.get("type", ""))
        return out

    def _load_dev_assets(self) -> dict[str, AssetRecord]:
        import pandas as pd

        sel = pd.read_parquet(os.path.join(self.root, "meta", "selection_v1.parquet"), columns=["uid", "hf_path",
                                                                                                "type"])
        recs: dict[str, dict] = {}
        for pat in ("thumbs_work/full/results_gpu*.jsonl", "thumbs_work/fix/results_gpu*.jsonl"):
            for p in sorted(glob.glob(os.path.join(self.root, pat))):
                with open(p) as fh:
                    for line in fh:
                        r = json.loads(line)
                        if r.get("status") == "ok":
                            recs[r["uid"]] = r
        out = {}
        for uid, hf, typ in zip(sel.uid, sel.hf_path, sel.type):
            r = recs.get(uid)
            if r is None:
                continue
            out[uid] = AssetRecord(uid, os.path.join(self.root, "objaverse", hf), float(r["canon_rot_z"]),
                                   float(r["canon_scale"]), tuple(float(x) for x in r["canon_offset"]),
                                   tuple(float(x) for x in r["canon_dims_m"]), typ)
        self.asset_source = "dev:selection_v1+thumbs_work"
        return out

    def asset(self, uid: str) -> AssetRecord:
        try:
            return self._load_assets()[uid]
        except KeyError:
            raise CatalogError(f"asset {uid!r} not in the asset table ({self.asset_source})") from None

    def has_asset(self, uid: str) -> bool:
        return uid in self._load_assets()


    def _load_materials(self) -> dict[str, MaterialRecord]:
        if self._materials is not None:
            return self._materials
        with self._load_lock:
            if self._materials is None:
                self._materials = self._read_materials()
        return self._materials

    def _read_materials(self) -> dict[str, MaterialRecord]:
        out = {}
        with open(os.path.join(self.root, "materials", "material_table.jsonl")) as fh:
            for line in fh:
                r = json.loads(line)
                d = os.path.join(self.root, r["dir"])
                res = r.get("resolution", "2K-JPG")
                maps = {}
                for m in r.get("maps", []):
                    p = os.path.join(d, f"{r['asset_id']}_{res}_{m}.jpg")
                    maps[m] = p
                size = r.get("physical_size_cm") or [200, 200]
                out[r["id"]] = MaterialRecord(r["id"], maps, (size[0] / 100.0, size[1] / 100.0), r.get("family", ""),
                                              tuple(r.get("mean_srgb", (0.5, 0.5, 0.5))))
        return out

    def material(self, mid: str) -> MaterialRecord:
        try:
            return self._load_materials()[mid]
        except KeyError:
            raise CatalogError(f"material {mid!r} not in material_table.jsonl") from None


    def _load_hdris(self) -> dict[str, str]:
        if self._hdris is not None:
            return self._hdris
        with self._load_lock:
            if self._hdris is None:
                out = {}
                with open(os.path.join(self.root, "hdri", "hdri_table.jsonl")) as fh:
                    for line in fh:
                        r = json.loads(line)
                        out[f"ph:{r['id']}"] = os.path.join(self.root, r["file"])
                self._hdris = out
        return self._hdris

    def hdri(self, hid: str) -> str:
        try:
            return self._load_hdris()[hid]
        except KeyError:
            raise CatalogError(f"hdri {hid!r} not in hdri_table.jsonl") from None


class DictCatalog:

    def __init__(self, assets: dict[str, AssetRecord], materials: dict[str, MaterialRecord],
                 hdris: dict[str, str]) -> None:
        self.assets, self.materials, self.hdris = assets, materials, hdris
        self.asset_source = "dict"

    def asset(self, uid: str) -> AssetRecord:
        if uid not in self.assets:
            raise CatalogError(uid)
        return self.assets[uid]

    def has_asset(self, uid: str) -> bool:
        return uid in self.assets

    def material(self, mid: str) -> MaterialRecord:
        if mid not in self.materials:
            raise CatalogError(mid)
        return self.materials[mid]

    def hdri(self, hid: str) -> str:
        if hid not in self.hdris:
            raise CatalogError(hid)
        return self.hdris[hid]
