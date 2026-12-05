# data/

The renderer and the retrieval step read this folder (`PREFSCENE_ROOT`, default: this folder).

| path | content | how to get it |
|---|---|---|
| `assets/asset_table.jsonl` | one row per 3D object: Objaverse uid, object type, placement, file path, canonical transform (rotation about z, scale, offset) and size in metres | in the repository |
| `objaverse_objects.tsv` | the 8,018 Objaverse objects: uid, licence, Sketchfab source URL, file path, md5 of the file used for the paper | in the repository |
| `assets/objaverse/glbs/<shard>/<uid>.glb` | Objaverse objects (CC-BY-4.0, CC-BY-SA-4.0, CC0-1.0) | `python scripts/download_objaverse.py` |
| `assets/materials/` | 236 ambientCG materials (2K JPG) and `material_table.jsonl` | `preferencescene_assets_cc0.zip` |
| `assets/hdri/` | 32 Poly Haven HDRIs (2K) and `hdri_table.jsonl` | `preferencescene_assets_cc0.zip` |
| `assets/procedural/` | 21 curtain meshes made from ambientCG fabrics, the rug designs, and `procedural_table.jsonl` | `preferencescene_assets_cc0.zip` |
| `assets/image_covers/<uid>.jpg` | image covers of the wall finish "image": canvas pictures extracted from 111 painting objects | `python scripts/build_covers.py` |
| `open_retrieval/open_features_v1.npz` | retrieval features of the object pool (Appendix C.2) | `open_features_v1.npz` |
| `render_work/` | created by the renderer: procedural furniture meshes and paint textures built on first use | - |
