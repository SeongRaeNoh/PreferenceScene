from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE))

from ps2.methods.llm_refine_open_start import BB_ENV, MR_START_ENV, LLMRefineOpenStart
from ps2.runner import registry, run

FLAG_FILE = CODE.parent / "configs" / "flags_method.env"


def method_flags() -> dict[str, str]:
    out = {}
    for ln in FLAG_FILE.read_text().splitlines():
        ln = ln.strip()
        if ln and not ln.startswith("#"):
            k, v = ln.split("=", 1)
            out[k] = v
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True, choices=("v4", "v4b", "v4_r1", "v4b_r1"))
    ap.add_argument("--instances", nargs="*", default=None, help="instance ids (default: every test instance)")
    ap.add_argument("--seeds", nargs="+", default=["0"])
    ap.add_argument("--run-name", default=None)
    ap.add_argument("--K", default="3", help="feedback turns per interaction")
    ap.add_argument("--episodes-parallel", default="1")
    ap.add_argument("--user-parallel", default="1")
    ap.add_argument("--render-preset", default="gpu_final", choices=("gpu_final", "cpu_final"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    for k, v in method_flags().items():
        os.environ[k] = v
    if os.environ.get(BB_ENV, "") not in ("", "gemma"):
        raise SystemExit(f"{BB_ENV} must be unset (decision model Jev) or 'gemma' (open model)")
    run_name = a.run_name or f"mref_test_{a.bench}"
    cache = CODE.parent / "runs" / run_name / "b1_cache"
    registry.register("llm_refine_open", lambda K, **kw: LLMRefineOpenStart(K=K, **kw))
    spec = 'llm_refine_open:{"cache_dir":"%s","label":"llm_refine_open"}' % cache
    sel = (["--instances", *a.instances] if a.instances else []) + ["--seeds", *a.seeds]
    argv = ["--run-name", run_name, "--bench-version", a.bench, "--split", "test", *sel, "--K", a.K,
            "--users", "v4", "--render-preset", a.render_preset, "--episodes-parallel", a.episodes_parallel,
            "--user-parallel", a.user_parallel, "--methods", spec, *(["--dry-run"] if a.dry_run else [])]
    print(f"method flags {method_flags()}, {MR_START_ENV}={os.environ.get(MR_START_ENV)}, "
          f"{BB_ENV}={os.environ.get(BB_ENV) or 'unset (Jev)'}; runner {' '.join(argv)}", flush=True)
    return run.main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
