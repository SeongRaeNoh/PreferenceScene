"""Rebuild the image covers of the wall finish "image" from the Objaverse objects.

An image cover is the canvas picture of a painting object, taken from the texture of its GLB file. The wall finish
"image" (code/ps2/realize/open/image_cover.py) retrieves one cover by CLIP similarity and draws it on a wall. The covers
are not distributed with the repository: this script extracts them from the objects that scripts/download_objaverse.py
downloads. The objects are the painting objects of code/ps2/realize/open/data/image_covers.npz that are in the
retrieval pool and not excluded in image_covers.json (111 objects).

Per object: load the GLB (trimesh scene, glTF frame, +Y up) and take the faces of textured materials. The canvas plane
is the face-normal direction with the largest textured area (normals within 25 degrees). Both opposite directions are
rasterized, and the one with the larger colour standard deviation is the front. The faces of the canvas material (the
textured material with the largest area in that direction) are rasterized orthographically onto the plane (right =
up x n, nearest texel, base colour factor applied, z-buffer along n) and cropped to the covered pixels; holes are
filled by inpainting (OpenCV, Telea). Output: OUT/<uid>.jpg, longest side 768 px, JPEG quality 90.

usage:
    pip install trimesh opencv-python-headless pillow numpy
    python scripts/download_objaverse.py --uids $(python scripts/build_covers.py --list-uids)
    python scripts/build_covers.py                  # writes data/assets/image_covers/<uid>.jpg
    python scripts/build_covers.py --workers 16 --out DIR

image_cover.py reads the covers from $PS2_IMAGE_COVERS, or else from $PREFSCENE_ROOT/assets/image_covers (default:
data/assets/image_covers). At the end the script compares each file with the md5 of the file used for the paper
(image_covers.json, field jpg_md5). Other versions of Pillow, OpenCV or trimesh can give other bytes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "code" / "ps2" / "realize" / "open" / "data"
MAXS = 768
COS = np.cos(np.radians(25))


def cover_uids() -> tuple[list[str], dict[str, str]]:
    z = np.load(DATA / "image_covers.npz")
    meta = json.loads((DATA / "image_covers.json").read_text())
    bad = set(meta["excluded"])
    uids = [str(u) for i, u in enumerate(z["uids"]) if bool(z["in_pool"][i]) and str(u) not in bad]
    return uids, meta.get("jpg_md5", {})


def _tex(mat):
    img = getattr(mat, "baseColorTexture", None)
    if img is None:
        img = getattr(mat, "image", None)
    fac = getattr(mat, "baseColorFactor", None)
    fac = np.ones(4) if fac is None else np.asarray(fac, float).ravel()
    if fac.max() > 1.0:
        fac = fac / 255.0
    return img, fac[:3]


def faces_of(scene):
    out = []
    for node in scene.graph.nodes_geometry:
        T, gname = scene.graph[node]
        g = scene.geometry[gname]
        vis = getattr(g, "visual", None)
        if vis is None or getattr(vis, "uv", None) is None or getattr(vis, "material", None) is None:
            continue
        img, fac = _tex(vis.material)
        if img is None:
            continue
        a = np.asarray(img.convert("RGB"))
        v = np.c_[g.vertices, np.ones(len(g.vertices))] @ np.asarray(T).T
        f = np.asarray(g.faces)
        out.append((v[:, :3][f], np.asarray(vis.uv)[f], a, fac, f"{gname}"))
    return out


def raster(parts, n, up):
    right = np.cross(up, n)
    right /= np.linalg.norm(right)
    upp = np.cross(n, right)
    sel = []
    for (tx, tu, img, fac, key) in parts:
        e1, e2 = tx[:, 1] - tx[:, 0], tx[:, 2] - tx[:, 0]
        nn = np.cross(e1, e2)
        ar = np.linalg.norm(nn, axis=1)
        ok = ar > 1e-12
        cosn = np.zeros(len(ar))
        cosn[ok] = (nn[ok] @ n) / ar[ok]
        m = cosn > COS
        if m.any():
            sel.append((tx[m], tu[m], img, fac, key, float(ar[m].sum() / 2)))
    if not sel:
        return None
    best = max(sel, key=lambda s: s[5])
    tx, tu, img, fac, key, area = best
    P = np.stack([tx @ right, tx @ upp], -1)
    D = tx @ n
    lo, hi = P.reshape(-1, 2).min(0), P.reshape(-1, 2).max(0)
    ext = np.maximum(hi - lo, 1e-6)
    sc = MAXS / ext.max()
    W, H = max(8, int(round(ext[0] * sc))), max(8, int(round(ext[1] * sc)))
    out = np.zeros((H, W, 3), np.float32)
    zb = np.full((H, W), -np.inf)
    cov = np.zeros((H, W), bool)
    th, tw = img.shape[:2]
    for i in range(len(P)):
        p = (P[i] - lo) * sc
        x0, y0 = np.floor(p.min(0)).astype(int)
        x1, y1 = np.ceil(p.max(0)).astype(int)
        x0, y0 = max(x0, 0), max(y0, 0)
        x1, y1 = min(x1, W - 1), min(y1, H - 1)
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        a, b, c = p
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-12:
            continue
        l0 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / den
        l1 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / den
        l2 = 1 - l0 - l1
        m = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
        if not m.any():
            continue
        z = l0 * D[i, 0] + l1 * D[i, 1] + l2 * D[i, 2]
        yy, xx = np.nonzero(m)
        gy, gx = yy + y0, xx + x0
        zz = z[m]
        front = zz > zb[gy, gx]
        if not front.any():
            continue
        gy, gx, zz = gy[front], gx[front], zz[front]
        L = np.stack([l0[m][front], l1[m][front], l2[m][front]], 1)
        uv = L @ tu[i]
        u = np.mod(uv[:, 0], 1.0)
        v = np.mod(uv[:, 1], 1.0)
        px = np.clip((u * tw).astype(int), 0, tw - 1)
        py = np.clip(((1 - v) * th).astype(int), 0, th - 1)
        out[gy, gx] = img[py, px, :3] * fac
        zb[gy, gx] = zz
        cov[gy, gx] = True
    out = out[::-1]
    cov = cov[::-1]
    return out, cov, key, area


def one(args):
    uid, glb, out_dir = args
    import trimesh
    try:
        sc = trimesh.load(glb, force="scene")
        parts = faces_of(sc)
        if not parts:
            return uid, {"err": "no textured geometry"}
        normals, areas = [], []
        for (tx, tu, img, fac, key) in parts:
            nn = np.cross(tx[:, 1] - tx[:, 0], tx[:, 2] - tx[:, 0])
            ar = np.linalg.norm(nn, axis=1)
            ok = ar > 1e-12
            normals.append(nn[ok] / ar[ok][:, None])
            areas.append(ar[ok] / 2)
        N, A = np.concatenate(normals), np.concatenate(areas)
        cand = N[np.argsort(-A)[:400]]
        score = [(A[(N @ c) > COS].sum(), tuple(c)) for c in cand]
        n = np.array(max(score)[1])
        up = np.array([0.0, 1.0, 0.0])
        if abs(n @ up) > 0.8:
            up = np.array([0.0, 0.0, -1.0]) if abs(n[2]) < 0.8 else np.array([0.0, 1.0, 0.0])
            up = up - (up @ n) * n
        up = up - (up @ n) * n
        up /= np.linalg.norm(up)
        best = None
        for s in (1.0, -1.0):
            r = raster(parts, s * n, up)
            if r is None:
                continue
            img, cov, key, area = r
            std = float(img[cov].std()) if cov.any() else 0.0
            if best is None or std > best[0]:
                best = (std, img, cov, key, area)
        if best is None:
            return uid, {"err": "no aligned faces"}
        std, img, cov, key, area = best
        ys, xs = np.nonzero(cov)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        img, cov = img[y0:y1, x0:x1], cov[y0:y1, x0:x1]
        import cv2
        u8 = np.clip(img, 0, 255).astype(np.uint8)
        if (~cov).any():
            u8 = cv2.inpaint(u8, (~cov).astype(np.uint8) * 255, 3, cv2.INPAINT_TELEA)
        from PIL import Image
        Image.fromarray(u8).save(os.path.join(out_dir, f"{uid}.jpg"), quality=90)
        return uid, {"w": int(u8.shape[1]), "h": int(u8.shape[0])}
    except Exception as e:   # noqa: BLE001
        return uid, {"err": f"{type(e).__name__}: {e}"[:200]}


def md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=os.environ.get("PREFSCENE_ROOT", str(REPO / "data")),
                    help="data root; the objects are read from ROOT/assets/<path> (default: $PREFSCENE_ROOT or data/)")
    ap.add_argument("--table", default=str(REPO / "data" / "assets" / "asset_table.jsonl"),
                    help="asset table with the uid, type and glb_path of each object")
    ap.add_argument("--out", default=None,
                    help="output folder (default: $PS2_IMAGE_COVERS, or else ROOT/assets/image_covers)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--list-uids", action="store_true", help="print the uids of the covers and exit")
    a = ap.parse_args()

    uids, ref_md5 = cover_uids()
    if a.list_uids:
        print(" ".join(uids))
        return 0
    assets = Path(a.root) / "assets"
    out = Path(a.out or os.environ.get("PS2_IMAGE_COVERS") or assets / "image_covers")
    rows = {}
    with open(a.table) as fh:
        for line in fh:
            r = json.loads(line)
            rows[r["uid"]] = r
    todo = [(u, str(assets / rows[u]["glb_path"]), str(out)) for u in uids]
    missing = [u for u, g, _o in todo if not os.path.isfile(g)]
    if missing:
        print(f"{len(missing)} of {len(todo)} objects are not in {assets} (first: {missing[0]}). Download them with:\n"
              f"    python scripts/download_objaverse.py --uids $(python scripts/build_covers.py --list-uids)",
              file=sys.stderr)
        return 1
    out.mkdir(parents=True, exist_ok=True)
    print(f"{len(todo)} painting objects -> {out}", flush=True)
    with Pool(max(1, a.workers)) as p:
        res = dict(p.map(one, todo, chunksize=1))
    err = {u: v["err"] for u, v in res.items() if "err" in v}
    same = [u for u in uids if u not in err and ref_md5.get(u) == md5(out / f"{u}.jpg")]
    print(f"written {len(uids) - len(err)}, failed {len(err)}; identical to the files used for the paper (md5): "
          f"{len(same)} of {len(uids)}")
    for u, e in sorted(err.items())[:20]:
        print("  failed:", u, e)
    return 0 if not err else 1


if __name__ == "__main__":
    sys.exit(main())
