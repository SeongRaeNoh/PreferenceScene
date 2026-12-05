import base64
import json
import os
import sys


def main() -> None:
    os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
    import numpy as np
    import torch
    import open_clip
    from sentence_transformers import SentenceTransformer
    torch.set_num_threads(int(os.environ.get("PS2_OPEN_ENCODER_THREADS", "4")))
    model, _, prep = open_clip.create_model_and_transforms("ViT-L-14", pretrained="laion2b_s32b_b82k", device="cpu")
    images = os.environ.get("PS2_RENDER_SELECT") == "1"
    if not images:
        model.visual = None
    model.eval()
    tok = open_clip.get_tokenizer("ViT-L-14")
    st = SentenceTransformer("all-mpnet-base-v2", device="cpu")
    out = sys.stdout
    out.write(json.dumps({"ready": True, "torch": torch.__version__, "open_clip": open_clip.__version__,
                          "threads": torch.get_num_threads()}) + "\n")
    out.flush()
    for line in sys.stdin:
        try:
            req = json.loads(line)
            texts = [str(t) for t in req["texts"]]
            with torch.no_grad():
                if req["op"] == "clip":
                    f = model.encode_text(tok(texts)).float()
                    f = f / f.norm(dim=-1, keepdim=True)
                    a = f.numpy()
                elif req["op"] == "sbert":
                    a = st.encode(texts, convert_to_tensor=True, show_progress_bar=False).float().numpy()
                elif req["op"] == "clip_image" and images:
                    from PIL import Image
                    x = torch.stack([prep(Image.open(p).convert("RGB")) for p in req["paths"]])
                    f = model.encode_image(x).float()
                    f = f / f.norm(dim=-1, keepdim=True)
                    a = f.numpy()
                else:
                    raise ValueError(f"op {req['op']!r}")
            a = np.ascontiguousarray(a, dtype=np.float32)
            resp = {"ok": True, "shape": list(a.shape), "b64": base64.b64encode(a.tobytes()).decode("ascii")}
        except Exception as e:
            resp = {"ok": False, "error": f"{type(e).__name__}: {e}"}
        out.write(json.dumps(resp) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
