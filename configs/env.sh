# Environment of PreferenceScene. Usage: source configs/env.sh (from any folder). Edit the URLs first.

# Model servers (OpenAI-compatible, for example vLLM), served under the model names given in README.md.
export PS2_LLM_URL=${PS2_LLM_URL:-http://127.0.0.1:8001}      # Gemma-4-31B: the method (plan update, initial plan, furnishing step)
export PS2_USER_URL=${PS2_USER_URL:-http://127.0.0.1:8002}    # Qwen3.8-27B: simulated user
export PS2_JUDGE_URL=${PS2_JUDGE_URL:-http://127.0.0.1:8003}  # GLM-4.6V-Flash: evaluator

# Decision model (Sec. 4.2).
#   PS2_MR_BB empty:  Jev, the hosted decision model of the main results. Needs your own TypeSafe API key in
#                     TYPESAFE_API_KEY (https://docs.typesafe.ai); requests are billed to that key.
#   PS2_MR_BB=gemma:  Gemma-4-31B at PS2_LLM_URL answers the same multiple-choice questions (Appendix E.13).
export PS2_MR_BB=${PS2_MR_BB-}
export PS2_MR_BB_WORKERS=${PS2_MR_BB_WORKERS:-16}

# Assets and rendering (README.md, "Assets" and "Rendering").
_PS_REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PREFSCENE_ROOT=${PREFSCENE_ROOT:-$_PS_REPO/data}       # holds assets/ and open_retrieval/
export PS2_RENDER_LIBS=${PS2_RENDER_LIBS:-$_PS_REPO/render_libs}
export PS2_BLENDER=${PS2_BLENDER:-blender}                    # Blender 4.5 executable
unset _PS_REPO
