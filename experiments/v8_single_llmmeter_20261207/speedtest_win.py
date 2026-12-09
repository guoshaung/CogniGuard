"""Step 1.4 speed test of the Windows ollama (through the Mac tunnel 127.0.0.1:11435).
    python speedtest_win.py qwen2.5:7b|qwen2.5:14b [tag]   (tag, e.g. "retest", is added to the output name)
Prompt: the longest real Sum Leaks prompt captured from a CoDef run on held-out scenario 58 (sensitive),
archive/cogniguard_data/xb2v2/speedtest/captured_prompts.jsonl.  /api/generate, num_ctx 8192, temperature 0, 3 requests.
"""
import json, subprocess, sys, requests
from pathlib import Path
D = Path("/Users/MBP/Exp/CogniGuard/archive/cogniguard_data/xb2v2/speedtest")
rows = [json.loads(l) for l in (D / "captured_prompts.jsonl").read_text().splitlines()]
best = max(rows, key=lambda r: r["prompt_eval_count"] or 0)
prompt = "\n\n".join(m["content"] for m in best["messages"])
model = sys.argv[1]
tag = f"_{sys.argv[2]}" if len(sys.argv) > 2 else ""
out = []
for i in range(3):
    r = requests.post("http://127.0.0.1:11435/api/generate", json={"model": model, "prompt": prompt, "stream": False,
                      "options": {"num_ctx": 8192, "temperature": 0}}, timeout=1800).json()
    pe, pd, ec, ed = r.get("prompt_eval_count"), r.get("prompt_eval_duration"), r.get("eval_count"), r.get("eval_duration")
    out.append({"i": i, "prompt_eval_count": pe, "prompt_tok_s": pe / (pd / 1e9) if pd else None,
                "eval_count": ec, "gen_tok_s": ec / (ed / 1e9) if ed else None, "total_s": r.get("total_duration", 0) / 1e9,
                "load_s": r.get("load_duration", 0) / 1e9})
    print(out[-1], flush=True)
smi = subprocess.run(["ssh", "-i", str(Path.home() / ".ssh/id_ed25519"), "guoshuang@100.73.23.65",
                      "nvidia-smi --query-gpu=memory.used,memory.total,utilization.gpu --format=csv,noheader & ollama ps"],
                     capture_output=True, text=True).stdout
print(smi)
(D / f"speed_{model.replace(':', '_')}{tag}.json").write_text(json.dumps({"model": model, "runs": out, "nvidia_smi_and_ollama_ps": smi}, indent=1))
