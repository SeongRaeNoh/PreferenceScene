from __future__ import annotations

import atexit
import base64
import collections
import json
import os
import select
import subprocess
import sys
import tempfile
import threading

ENCODER_PY = os.environ.get("PS2_OPEN_ENCODER_PY",
                            "python")
HF_HOME = os.environ.get("PS2_OPEN_HF_HOME", os.path.join(os.path.expanduser("~"), ".cache", "huggingface"))
THREADS = int(os.environ.get("PS2_OPEN_ENCODER_THREADS", "4"))
START_TIMEOUT_S, CALL_TIMEOUT_S, CACHE_MAX = 600.0, 300.0, 8192

_LOCK = threading.RLock()
_BACKEND = None
_CACHE: "collections.OrderedDict[tuple[str, str], object]" = collections.OrderedDict()
_FAKE = None
IMAGES = os.environ.get("PS2_RENDER_SELECT") == "1"


class _InProcess:
    name = "in-process"

    def __init__(self):
        import torch
        import open_clip
        from sentence_transformers import SentenceTransformer
        torch.set_num_threads(THREADS)
        self.torch = torch
        self.model, _, self.prep = open_clip.create_model_and_transforms("ViT-L-14", pretrained="laion2b_s32b_b82k",
                                                                         device="cpu")
        if not IMAGES:
            self.model.visual = None
        self.model.eval()
        self.tok = open_clip.get_tokenizer("ViT-L-14")
        self.st = SentenceTransformer("all-mpnet-base-v2", device="cpu")

    def encode(self, op, texts):
        import numpy as np
        with self.torch.no_grad():
            if op == "clip":
                f = self.model.encode_text(self.tok(texts)).float()
                return np.ascontiguousarray((f / f.norm(dim=-1, keepdim=True)).numpy(), dtype=np.float32)
            return np.ascontiguousarray(
                self.st.encode(texts, convert_to_tensor=True, show_progress_bar=False).float().numpy(), dtype=np.float32)

    def encode_images(self, paths):
        import numpy as np
        from PIL import Image
        with self.torch.no_grad():
            x = self.torch.stack([self.prep(Image.open(p).convert("RGB")) for p in paths])
            f = self.model.encode_image(x).float()
            return np.ascontiguousarray((f / f.norm(dim=-1, keepdim=True)).numpy(), dtype=np.float32)


class _Child:
    name = "child"

    def __init__(self):
        server = os.path.join(os.path.dirname(os.path.abspath(__file__)), "encoder_server.py")
        env = dict(os.environ, CUDA_VISIBLE_DEVICES="", HF_HOME=HF_HOME, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                   OMP_NUM_THREADS=str(THREADS), MKL_NUM_THREADS=str(THREADS), TOKENIZERS_PARALLELISM="false",
                   PS2_OPEN_ENCODER_THREADS=str(THREADS))
        self.err = tempfile.TemporaryFile()
        self.p = subprocess.Popen([ENCODER_PY, "-I", server], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=self.err, env=env, text=True, bufsize=1)
        self.info = json.loads(self._readline(START_TIMEOUT_S))
        if not self.info.get("ready"):
            raise RuntimeError(f"encoder child did not start: {self.info}")

    def _stderr_tail(self) -> str:
        try:
            self.err.seek(0)
            return self.err.read()[-2000:].decode("utf-8", "replace")
        except Exception:
            return ""

    def _readline(self, timeout: float) -> str:
        r, _, _ = select.select([self.p.stdout], [], [], timeout)
        line = self.p.stdout.readline() if r else ""
        if not line:
            rc = self.p.poll()
            raise RuntimeError(f"encoder child gave no answer (rc {rc}, timeout {timeout}s): {self._stderr_tail()}")
        return line

    def encode(self, op, texts):
        import numpy as np
        self.p.stdin.write(json.dumps({"op": op, "texts": texts}) + "\n")
        self.p.stdin.flush()
        resp = json.loads(self._readline(CALL_TIMEOUT_S))
        if not resp.get("ok"):
            raise RuntimeError(f"encoder child error: {resp.get('error')}")
        return np.frombuffer(base64.b64decode(resp["b64"]), dtype=np.float32).reshape(resp["shape"]).copy()

    def encode_images(self, paths):
        import numpy as np
        self.p.stdin.write(json.dumps({"op": "clip_image", "texts": [], "paths": [str(p) for p in paths]}) + "\n")
        self.p.stdin.flush()
        resp = json.loads(self._readline(CALL_TIMEOUT_S))
        if not resp.get("ok"):
            raise RuntimeError(f"encoder child error: {resp.get('error')}")
        return np.frombuffer(base64.b64decode(resp["b64"]), dtype=np.float32).reshape(resp["shape"]).copy()

    def close(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=30)
        except Exception:
            self.p.kill()
            self.p.wait(timeout=30)
        for f in (self.p.stdout, self.err):
            try:
                f.close()
            except Exception:
                pass


def _backend():
    global _BACKEND
    if _BACKEND is None:
        try:
            import torch, open_clip, sentence_transformers
            have = True
        except ImportError:
            have = False
        _BACKEND = _InProcess() if have else _Child()
    return _BACKEND


def backend_name() -> str:
    with _LOCK:
        return "fake" if _FAKE is not None else _backend().name


def encode(op: str, texts: list[str]):
    global _BACKEND
    import numpy as np
    if op not in ("clip", "sbert"):
        raise ValueError(f"op {op!r}")
    texts = [str(t) for t in texts]
    with _LOCK:
        todo = [t for t in dict.fromkeys(texts) if (op, t) not in _CACHE]
        if todo:
            if _FAKE is not None:
                vec = np.asarray(_FAKE(op, todo), dtype=np.float32)
            else:
                try:
                    vec = _backend().encode(op, todo)
                except RuntimeError:
                    if isinstance(_BACKEND, _Child):
                        _BACKEND.close()
                        _BACKEND = None
                        vec = _backend().encode(op, todo)
                    else:
                        raise
            for t, v in zip(todo, vec):
                _CACHE[(op, t)] = v
                if len(_CACHE) > CACHE_MAX:
                    _CACHE.popitem(last=False)
        out = np.stack([_CACHE[(op, t)] for t in texts])
        for t in texts:
            _CACHE.move_to_end((op, t))
    return out


def encode_images(paths: list[str]):
    global _BACKEND
    if not IMAGES:
        raise RuntimeError("image features need env PS2_RENDER_SELECT=1 (otherwise the image tower is not loaded)")
    with _LOCK:
        try:
            return _backend().encode_images(list(paths))
        except RuntimeError:
            if isinstance(_BACKEND, _Child) and _BACKEND.p.poll() is not None:
                _BACKEND.close()
                _BACKEND = None
                return _backend().encode_images(list(paths))
            raise


def set_fake_for_test(fn) -> None:
    global _FAKE
    with _LOCK:
        _FAKE = fn
        _CACHE.clear()


def close() -> None:
    global _BACKEND
    with _LOCK:
        if isinstance(_BACKEND, _Child):
            _BACKEND.close()
        _BACKEND = None
        _CACHE.clear()


atexit.register(close)


if __name__ == "__main__":
    v = encode("clip", sys.argv[1:] or ["a 3D model of a sofa"])
    print(backend_name(), v.shape, float((v * v).sum(-1).mean()))
