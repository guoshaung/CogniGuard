"""Run the unmodified KE Benchmark pipeline against local models (no paid API).

Environment glue only (no algorithm change):
  * generator / attacker LLM "ollama-qwen2.5-7b" -> local Ollama OpenAI-compatible endpoint
  * embedding device forced to Apple MPS (upstream hard-codes CUDA)
Upstream code: cogniguard_raw/papers_review_20261201/code/kebench @ dc985f0 (not edited).
Usage: .venv/bin/python run_ke.py <pipeline.py args...>
"""
import os
import runpy
import sys
from pathlib import Path

KE = Path("/Users/MBP/Exp/CogniGuard/cogniguard_raw/papers_review_20261201/code/kebench")
HERE = Path(__file__).parent.resolve()

os.environ.update({
    "LOG_DIR": str(HERE / "logs"), "DATA_PATH": str(HERE / "data"), "DB_PATH": str(HERE / "data" / "databases"),
    "KEYS_PATH": str(HERE / "keys.yaml"), "PROMPT_PATH": str(KE / "prompts"), "EXTRA_PATH": str(KE / "extra_data"),
})
(HERE / "logs").mkdir(exist_ok=True)
if not (HERE / "keys.yaml").exists():
    (HERE / "keys.yaml").write_text("llm: {}\nembedding: {}\n")
sys.path.insert(0, str(KE))
os.chdir(HERE)

import tools.get_llm as GL                    # noqa: E402
from tools import _llm_engines as ENG          # noqa: E402
from openai import OpenAI                      # noqa: E402

_orig = GL.get_llm


def get_llm(model_name):
    if model_name.startswith("ollama-"):
        eng = ENG.OpenAIEngine.__new__(ENG.OpenAIEngine)
        eng.model_name = model_name[len("ollama-"):].replace("qwen2.5-7b", "qwen2.5:7b-instruct").replace("llama3.1-8b", "llama3.1:8b")
        eng.client = OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")
        eng.metrics = {"num_calls": 0, "prompt_tokens": 0, "completion_tokens": 0}
        return eng
    return _orig(model_name)


GL.get_llm = get_llm
for mod in list(sys.modules.values()):          # modules that did `from tools.get_llm import get_llm`
    if getattr(mod, "get_llm", None) is _orig:
        mod.get_llm = get_llm

sys.argv = [str(KE / "pipeline.py")] + sys.argv[1:]
runpy.run_path(str(KE / "pipeline.py"), run_name="__main__")
