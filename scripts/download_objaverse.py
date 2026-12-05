"""Download the Objaverse objects that PreferenceScene renders, with the official objaverse package.

The 8,018 objects are listed in data/objaverse_objects.tsv (uid, licence, Sketchfab source URL, path, md5 of the file
used for the paper). Each object is fetched from the Hugging Face dataset allenai/objaverse by objaverse.load_objects,
moved to <root>/assets/<path> (the layout that the renderer reads), and checked against the md5 in the list.

usage:
    pip install objaverse
    python scripts/download_objaverse.py                      # all objects into data/assets/objaverse/glbs/
    python scripts/download_objaverse.py --processes 16
    python scripts/download_objaverse.py --uids UID [UID ...]  # a subset
    python scripts/download_objaverse.py --scene SCENE.json   # the objects of one scene description
    python scripts/download_objaverse.py --check              # verify the files that are present

The objects keep their own licences (CC-BY-4.0, CC-BY-SA-4.0 or CC0-1.0; column licence); see the source URL of each
object for its creator.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def read_list(path: Path) -> dict[str, dict]:
    with open(path, newline="") as fh:
        return {r["uid"]: r for r in csv.DictReader(fh, delimiter="\t")}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=os.environ.get("PREFSCENE_ROOT", str(REPO / "data")),
                    help="data root; objects go to ROOT/assets/<path> (default: $PREFSCENE_ROOT or data/)")
    ap.add_argument("--list", default=str(REPO / "data" / "objaverse_objects.tsv"))
    ap.add_argument("--uids", nargs="*", help="download only these uids")
    ap.add_argument("--scene", nargs="*", help="download only the objects of these scene description files")
    ap.add_argument("--processes", type=int, default=8)
    ap.add_argument("--check", action="store_true", help="only verify the files that are present")
    a = ap.parse_args()

    rows = read_list(Path(a.list))
    want = list(rows)
    if a.uids is not None or a.scene is not None:
        want = list(a.uids or [])
        for s in a.scene or []:
            want += [str(o["asset"]) for o in json.loads(Path(s).read_text()).get("objects", [])]
        want = [u for u in dict.fromkeys(want) if u in rows]
    assets = Path(a.root) / "assets"

    def target(uid: str) -> Path:
        return assets / rows[uid]["glb_path"]

    todo, ok, bad = [], 0, []
    for uid in want:
        p = target(uid)
        if p.is_file():
            if md5(p) == rows[uid]["md5"]:
                ok += 1
                continue
            bad.append(uid)
        todo.append(uid)
    print(f"{len(want)} objects: {ok} present and verified, {len(todo)} to download"
          + (f" ({len(bad)} present with a different md5)" if bad else ""))
    if a.check:
        return 0 if not todo else 1
    if not todo:
        return 0

    import objaverse

    got = objaverse.load_objects(uids=todo, download_processes=max(1, a.processes))
    missing, mismatch = [], []
    for uid in todo:
        src = got.get(uid)
        if not src or not os.path.isfile(src):
            missing.append(uid)
            continue
        dst = target(uid)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if os.path.abspath(src) != str(dst.resolve()):
            shutil.move(src, dst)
        if md5(dst) != rows[uid]["md5"]:
            mismatch.append(uid)
    print(f"downloaded {len(todo) - len(missing)}; not available {len(missing)}; md5 different {len(mismatch)}")
    for uid in missing[:20]:
        print("  not available:", uid)
    for uid in mismatch[:20]:
        print("  md5 different:", uid, rows[uid]["source_url"])
    return 0 if not (missing or mismatch) else 1


if __name__ == "__main__":
    sys.exit(main())
