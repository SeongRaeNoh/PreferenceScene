# PreferenceScene: Personalized Indoor Scene Synthesis from Feedback

[![Website](https://img.shields.io/badge/Website-Visit-blue)](https://seongraenoh.github.io/preferencescene/)
[![arXiv](https://img.shields.io/badge/arXiv-2611.32099-b31b1b.svg)](https://arxiv.org/abs/2611.32099)

Seongrae Noh, RyunHa Lee, HyeongYeop Kang

<p align="center">
  <img src="assets/teaser.jpg" alt="Four simulated users of the test set, each with a persona summary, the 3D room that PreferenceScene reached after three feedback turns, and a quote from the instruction" width="100%">
</p>

*PreferenceScene designs a room for the person who asks. Four simulated users of our test set, each with a summary of
the persona, the 3D scene that PreferenceScene reached after three turns, and a quote from the instruction. Insets: the
whole scene.*

PreferenceScene addresses personalized indoor scene synthesis under hidden user preferences: over several turns, the
system shows a 3D scene, and the user, who sees only rendered images of the scene, replies with brief free-form feedback
and a satisfaction score. A large language model keeps an explicit estimate of the user's preferences for every design
attribute of the room and, after each turn, infers the taste behind the feedback and revises the whole estimate,
including the parts that the feedback does not mention. A scene instantiation module builds every estimated value as its
own part of the room (surfaces, lighting, textiles, furniture and their arrangement), so that each part can follow the
user's preferences.

This repository holds the code of PreferenceScene and its benchmark (all 320 instances: 40 development and 120 test
instances per instruction form): the method (plan update
from user feedback with a decision model), scene instantiation (plan to 3D scene description), the Blender renderer, the
simulated user, and the evaluator (pAMR). Section references ("Sec. 4", "Appendix B.3") point to the
[arXiv paper](https://arxiv.org/abs/2611.32099).

## Repository layout

| folder or file | content | paper |
|---|---|---|
| `code/ps2/methods/` | the method (`llm_refine_open_start.py`: class `LLMRefineOpenStart`; `llm_refine_open.py`; prompts in `prompts/mr_*.txt`) | Sec. 4.1, 4.2; Appendix B.1, B.2, B.4 |
| `code/ps2/editor_b1.py`, `editor.py`, `judges_backend.py`, `jev.py`, `start_pick.py`, `b1_candidates.py` | candidate values, the multiple-choice questions of the decision model, the initial plan, and the open-model backbone (`PS2_MR_BB=gemma`) | Sec. 4.1, 4.2; Appendix B.1, B.2, C.1, E.13 |
| `code/ps2/realize/` | scene instantiation: plan to 3D scene description (layout, procedural furniture, retrieval, materials, lighting); `open/dens1.py` is the furnishing step | Sec. 4.3; Appendix C.1-C.9; furnishing: Appendix B.3 |
| `code/ps2/realize/server/` | Blender render driver (`ps2_render.py`), procedural furniture builder (`blender/build_proc.py`, `blender/proclib_glb.py`), Blender workers (`blender/worker_cpu.py`, `blender/worker_gpu.py`) | Appendix C.10 |
| `render_libs/` | scene renderer library used by the render driver: asset catalogue, render plan, cameras, room geometry, worker pool (`facet/render/`), scene schema (`facet/core/schema.py`), rugs (`facet/assets/procedural.py`), and the scene-description adapter `r2u_render.py` | Appendix C.10 |
| `code/ps2/runner/` | interaction runner: K = 3 feedback turns per interaction, renders, simulated user, records | Sec. 3, 6.1; Appendix D.1 |
| `code/ps2/users/` | simulated user (`vlm_user.py`, prompt `vlm_user_prompt_v4.txt`) | Appendix A.4 |
| `code/ps2/eval/fidelity.py` | evaluator: one multiple-choice question per schema attribute, asked in schema order and in reversed order | Appendix A.7, D.4 |
| `code/scripts/eval/pamr.py` | pAMR per interaction and per method, percentile bootstrap over instances | Appendix A.7, D.4 |
| `code/scripts/run_interaction.py` | entry point: runs interactions of the method | - |
| `code/scripts/final_pass/fp4_rebuild.py`, `configs/box_f.py` | applies the furnishing step to the scenes of finished interactions | Appendix B.3 |
| `code/tests/` | offline unit tests (open-model backbone, decision-model client) | Appendix E.13 |
| `bench/` | development and test splits of both instruction forms (40 and 120 instances per form; all results of the paper are measured on the test split): `instances_v4` (Explicit), `instances_v4b` (Implicit), `instances_room1_v4[b]` (dining room and office); hidden profiles (`profiles_*`; 6 test and 2 development profiles per room); attribute schemas (`schema_v3`); split files (`split_*.json`, lists `dev` and `test`) | Sec. 5; Appendix A.1-A.3, J |
| `configs/` | endpoints and paths (`env.sh`), method switches (`flags_method.env`), furnishing-step switches (`flags_final_pass_v3d0.env`) | - |
| `data/` | asset table, Objaverse object list, and the place for the downloaded assets (`data/README.md`) | Appendix C.2, C.10 |
| `scripts/download_objaverse.py` | downloads the Objaverse objects | - |
| `scripts/build_covers.py` | extracts the image covers (canvas pictures of painting objects) from the downloaded objects | - |
| `examples/scene_living_room.json` | a scene description from a finished interaction (input of the renderer) | Appendix C.10 |

An instance file holds the room type, the instruction (`query`), the persona, the hidden profile (`hidden_profile`,
the value of every attribute; never shown to the method), the taste narrative of the simulated user and the
generator's checks. A method may read only the room type, the instruction, the persona and the room schema
(`ps2/bench.py`, `public_view`).

The Python sources of the method and the renderer are distributed without comments.

## Installation

```bash
git clone https://github.com/SeongRaeNoh/PreferenceScene.git
cd PreferenceScene
python -m venv .venv && source .venv/bin/activate      # Python 3.11 or newer
pip install numpy pillow pytest
```

- Rendering needs Blender 4.5 (the paper used 4.5.14 LTS; https://www.blender.org/download/lts/). Set `PS2_BLENDER`
  to its executable if `blender` is not on the `PATH`.
- Retrieval (Appendix C.2) encodes text with the CLIP (OpenCLIP ViT-L/14, `laion2b_s32b_b82k`) and SBERT
  (`all-mpnet-base-v2`) encoders that Holodeck uses. They run in a separate Python environment with `torch`,
  `open_clip_torch` and `sentence-transformers`; set `PS2_OPEN_ENCODER_PY` to its Python executable.

## Model servers

The method, the simulated user and the evaluator call three OpenAI-compatible model servers (for example vLLM), served
under these model names:

| role | served model name | Hugging Face model (revision) | URL variable |
|---|---|---|---|
| method, furnishing step; decision model with `PS2_MR_BB=gemma` | `gemma-4-31b-it-qat` | `google/gemma-4-31B-it-qat-w4a16-ct` (`52f3f65`) | `PS2_LLM_URL` |
| simulated user | `qwen3.8-27b-fp8` | `Qwen/Qwen3.8-27B-FP8` (`017b9c7`) | `PS2_USER_URL` |
| evaluator | `glm-4.6v-flash` | `zai-org/GLM-4.6V-Flash` (`411bb4d`) | `PS2_JUDGE_URL` |

Edit the URLs in `configs/env.sh`, then `source configs/env.sh`.

## Decision model: Jev (TypeSafe API) or Gemma

The method asks its multiple-choice questions (Sec. 4.2) to a decision model.

- **Jev** (`PS2_MR_BB` empty, the default of `configs/env.sh`). The main results of the paper use Jev, the hosted
  decision model of TypeSafe (model `jev-1.13.0`). Use your own TypeSafe API key (https://docs.typesafe.ai):

  ```bash
  export TYPESAFE_API_KEY=...        # your key; requests are billed to it
  ```

  `code/ps2/jev.py` then sends each request to `https://api.typesafe.ai/v1/systemone`. Every interaction makes many
  requests; check the cost on a few instances before a full run. TypeSafe may retire the pinned version `jev-1.13.0`;
  `export PS2_JEV_MODEL=<model id>` selects another model id (for example one listed by
  `GET https://api.typesafe.ai/v1/models`), and the results can then differ from the paper.
- **Gemma** (`PS2_MR_BB=gemma`). Gemma-4-31B at `PS2_LLM_URL` answers the same questions, and no API key is
  needed. Appendix E.13 reports this variant.

  ```bash
  export PS2_MR_BB=gemma
  ```

## Assets

The renderer reads the assets from `data/assets/` (`PREFSCENE_ROOT=data`); retrieval reads
`data/open_retrieval/open_features_v1.npz`. `data/README.md` lists the layout.

1. Materials, HDRIs, curtains and rugs (CC0; 3.8 GB, md5 `e720e6fbc04edc949d76de3c13dd6aa5`):
   [preferencescene_assets_cc0.zip](https://drive.google.com/file/d/1I1xYjHp8GXkMmoiJNnsBzc9pQ6dTKFZG/view?usp=sharing). Unzip it into
   `data/`:

   ```bash
   unzip preferencescene_assets_cc0.zip -d data/
   ```

   It holds 236 ambientCG materials (2K JPG), 32 Poly Haven HDRIs (2K), 21 curtain meshes made from ambientCG
   fabrics, the 24 rug designs, their tables, and `data/assets/LICENSES.md`.
2. Retrieval features (53 MB, md5 `05dbf91a4f878405de146a66ed618b2f`):
   [open_features_v1.npz](https://drive.google.com/file/d/1-NkVFJLhFpURvoMN0bHlBVLXIRomqbwI/view?usp=sharing). Place it at
   `data/open_retrieval/open_features_v1.npz`. It holds the CLIP and SBERT features of the 6,793 pool objects, taken
   from the objathor feature release (version 2023_09_23) that Holodeck uses, and the CLIP features of the material
   and colour names.
3. Objaverse objects (8,018 objects, 37.9 GB; CC-BY-4.0, CC-BY-SA-4.0 or CC0-1.0). The objects are not re-hosted;
   download them from the Objaverse release on Hugging Face (`allenai/objaverse`) with the official `objaverse`
   package:

   ```bash
   pip install objaverse
   python scripts/download_objaverse.py --processes 16                      # all objects
   python scripts/download_objaverse.py --scene examples/scene_living_room.json   # only the objects of one scene
   ```

   The script places each file at `data/assets/objaverse/glbs/<shard>/<uid>.glb` and checks it against the md5 of the
   file used for the paper. `data/objaverse_objects.tsv` lists each object's licence and Sketchfab page (creator and
   licence terms).
4. Image covers (111 JPEG files). The wall finish "image" draws the canvas picture of a painting object on a wall.
   These pictures come from the textures of Objaverse objects and are not re-hosted either; extract them from the
   downloaded objects:

   ```bash
   pip install trimesh opencv-python-headless
   python scripts/download_objaverse.py --uids $(python scripts/build_covers.py --list-uids)   # if not all objects are downloaded
   python scripts/build_covers.py
   ```

   The script writes `data/assets/image_covers/<uid>.jpg` (`PS2_IMAGE_COVERS` selects another folder) and compares
   each file with the md5 of the file used for the paper; with trimesh 5.1.0, OpenCV 5.0.0, Pillow 12.3.0 and NumPy
   2.4.6 the 111 files are byte-identical to them. Building a scene whose wall finish is "image" stops with an error
   while covers are missing.

`code/ps2/realize/data/catalog_v1.json.gz` lists every asset the code can draw from: the 8,018 Objaverse objects
(field `uid`), 236 ambientCG materials (`id`), 32 Poly Haven HDRIs, 24 rugs and 21 curtains.
`code/ps2/realize/open/data/pool_ids_v1.json` lists the retrieval pool: 6,793 object uids and 236 material ids
(Appendix C.2). `code/ps2/realize/data/style_rank_v5.json` lists, per room type, style value and object type, the 40
best-ranked object uids.

## Rendering a scene description

`code/ps2/realize/server/ps2_render.py` builds a scene description in Blender (Cycles) and renders the cutaway and
eye-level views (Appendix C.10). Procedural furniture (`ps2:` assets) is built on first use and kept in
`data/render_work/`.

```bash
source configs/env.sh
python scripts/download_objaverse.py --scene examples/scene_living_room.json
python code/ps2/realize/server/ps2_render.py batch --scenes examples/scene_living_room.json --out renders/ \
    --device cpu --workers 1 --threads 8 --quality final
```

The views are written to `renders/<scene_id>/{cutaway,eye_A}.png`. `--device gpu --gpu 0` renders with CUDA
(`PS2_GPU_BACKEND=OPTIX` for OptiX).

## Run one interaction

```bash
source configs/env.sh
cd code
python scripts/run_interaction.py --bench v4 --instances bathroom_g1_p1 --seeds 0 --dry-run   # plan only
python scripts/run_interaction.py --bench v4 --instances bathroom_g1_p1 --seeds 0
```

`--bench v4b` runs the Implicit form; `--bench v4_r1` / `v4b_r1` the dining-room and office instances. Without
`--instances` every test instance of the bench is run; development instances are run by naming them with `--instances`
(ids in the `dev` list of `bench/split_*.json`). Renders use the GPU (`--render-preset gpu_final`, the
setting of the paper); `--render-preset cpu_final` renders on the CPU. The record of each interaction is written to
`runs/mref_test_<bench>/episodes/llm_refine_open/`, with the renders in `runs/render_cache/`.

## Furnishing step

The furnishing step (`code/scripts/final_pass/fp4_rebuild.py`, mode `v3d0`, Appendix B.3) runs after the
interactions of a run have finished:

```bash
source configs/env.sh
cd code
set -a; source ../configs/flags_method.env; set +a
FP4_MODE=v3d0 python scripts/final_pass/fp4_rebuild.py --run mref_test_v4 --stages final
```

The script sends its Gemma requests to `PS2_LLM_URL` (`FP_GEMMA_URL` overrides it).

For each final scene it rebuilds the recorded plan, checks that the rebuilt scene equals the recorded one (scene
hash), asks Gemma-4-31B once for floor pieces, small objects and wall pieces, and places them with collision tests
(switches in `configs/flags_final_pass_v3d0.env`). `configs/box_f.py` counts colliding objects for the record with
two scene-metric modules that are not included (`PS2_BOX_LIBS`); without them these counts are empty and the
furnished scene is the same.

## Evaluation

`ps2/eval/fidelity.py` reads the two views of a final scene (cutaway and eye-level, longer side 1024 px) and asks the
evaluator one multiple-choice question per attribute of the room schema, once with the options in schema order and
once in reversed order (temperature 0, one option letter). pAMR of an interaction is the mean over the attributes of
the mean over the two orders of 1[evaluator's value = hidden value]. `scripts/eval/pamr.py` averages over seeds within
an instance, then over instances, with a 95% percentile bootstrap over instances (10,000 draws):

```bash
cd code
python scripts/eval/pamr.py ask --runs ../runs/mref_test_v4 --out ../runs/pamr_v4 --bench-version v4
python scripts/eval/pamr.py report --runs ../runs/mref_test_v4 --out ../runs/pamr_v4 --methods llm_refine_open --bench-version v4
```

## Tests

```bash
cd code
python -m pytest -q tests -k "not editor_b1"
```

`tests/test_bb_openjev.py` tests the open-model backbone with a fake model server on 127.0.0.1;
`tests/test_jev_modes.py` tests the decision-model client (direct TypeSafe API and relay) with a fake server. The
deselected tests named `test_editor_b1_*` import the test module `test_editor_b1`, which is not included because it
reads run outputs that are not included.

## Citation

```bibtex
@article{noh2026preferencescene,
  title   = {PreferenceScene: Personalized Indoor Scene Synthesis from Feedback},
  author  = {Noh, Seongrae and Lee, RyunHa and Kang, HyeongYeop},
  journal = {arXiv preprint arXiv:2611.32099},
  year    = {2026}
}
```

## Acknowledgements

The 3D objects come from [Objaverse](https://objaverse.allenai.org/) (each object under its own Sketchfab licence;
`data/objaverse_objects.tsv`). The retrieval encoders, the object annotations and the retrieval features follow
[Holodeck](https://github.com/allenai/Holodeck) and [objathor](https://github.com/allenai/objathor). Materials come
from [ambientCG](https://ambientcg.com/) and HDRIs from [Poly Haven](https://polyhaven.com/) (both CC0). Rendering uses
[Blender](https://www.blender.org/) Cycles.
